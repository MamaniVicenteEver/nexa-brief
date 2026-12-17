import { resolveApiUrl } from "@/infrastructure/api/http-client";

export const libraryPath = "/api/v1/showcase/thumbnail-library";
const assetRoot = `${libraryPath}/editor-assets`;

export interface CardRecipe {
  id: string;
  number: number;
  base_id: string;
  category_id: string;
  design_id: string | null;
  name: string;
  family: string;
  description: string;
  use_if: string;
  avoid_if: string;
  format: string;
  shared: boolean;
  size: [number, number];
  preview_url: string;
}

type Strings = Record<string, string>;
type Framing = { x: number; y: number; zoom: number };

export interface EditorInputs {
  id: string;
  texts: Strings;
  images: Strings;
  colors: Strings;
  details?: Record<string, boolean>;
  framing?: Record<string, Framing>;
  brand?: "logo" | "text" | "none";
}

export interface ImageGuide {
  search?: string;
  background?: string;
  framing?: string;
  query?: string;
  rejectIf?: string;
  requiresAlpha?: boolean;
  mirrorHorizontal?: boolean;
  targetSizePx?: [number, number];
  variable?: string;
  generation?: {
    name: string;
    criterion?: string;
    instruction?: string;
    correct?: string;
    dependencies?: string[];
    allowGeneration?: boolean;
  };
}

export interface EditorRecipe {
  id: string;
  renderer?: string;
  size: [number, number];
  layers: unknown[];
  inputs: EditorInputs;
  examples?: { name: string; inputs: Partial<EditorInputs> }[];
  guide: {
    design?: string;
    origin?: { name: string };
    variant?: string;
    slug?: string;
    brand?: string;
    adaptation?: string;
    checkAt320px?: string;
    texts: Record<string, { content?: string; suggestedMaxCharacters?: number; optional?: boolean }>;
    colors: Strings;
    images: Record<string, ImageGuide>;
    details?: Strings;
    decision?: {
      order?: string[];
      requirement?: string;
      correction?: string;
      finish?: string;
      onFailure?: string;
      alternative?: { id?: string; condition?: string };
    };
  };
}

type Renderer = { render: (recipe: EditorRecipe, inputs: EditorInputs) => Promise<HTMLCanvasElement> };
let renderer: Promise<Renderer> | undefined;

export function loadRenderer() {
  renderer ??= new Promise<Renderer>((resolve, reject) => {
    const css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = resolveApiUrl(`${assetRoot}/engine/fonts.css`);
    const script = document.createElement("script");
    script.src = resolveApiUrl(`${assetRoot}/engine/canvas-renderer.js`);
    function fail() {
      css.remove();
      script.remove();
      reject(new Error("No se pudo cargar el editor de miniaturas."));
    }
    css.onerror = script.onerror = fail;
    css.onload = () => document.head.append(script);
    script.onload = () => {
      const engine = (window as Window & { nodeatlas?: Renderer }).nodeatlas;
      if (engine) resolve(engine);
      else fail();
    };
    document.head.append(css);
  }).catch((error: unknown) => {
    renderer = undefined;
    throw error;
  });
  return renderer;
}

export function mediaUrl(path: string) {
  return path.startsWith("data:") ? path : resolveApiUrl(`${assetRoot}/${path}`);
}

export function drawRecipe(recipe: EditorRecipe, inputs: EditorInputs) {
  const urls = (images: Strings) => Object.fromEntries(Object.entries(images).map(([key, value]) => [key, mediaUrl(value)]));
  return loadRenderer().then((engine) => engine.render(
    { ...recipe, inputs: { ...recipe.inputs, images: urls(recipe.inputs.images) } },
    { ...inputs, images: urls(inputs.images) },
  ));
}

export const activeImage = (inputs: EditorInputs, key: string) => key !== "logo" || inputs.brand === "logo";
export const activeText = (inputs: EditorInputs, key: string) => key !== "brand" || !inputs.brand || inputs.brand === "text";

const labels: Strings = {
  year: "Año", brand: "Marca", channel: "Canal", background: "Fondo", cutout: "Recorte", clip: "Recorte", subject: "Protagonista",
  text: "Texto", accent: "Acento", ink: "Tinta", gray: "Gris", secondary: "Secundario", headline: "Titular",
  start: "Inicio", action: "Acción", topic: "Tema", period: "Periodo", place: "Lugar", series: "Serie",
  line1: "Línea 1", line2: "Línea 2", globe: "Globo", symbol: "Símbolo", map: "Mapa", portrait: "Retrato",
  character: "Personaje", logo: "Logo", outline: "Contorno", emphasis: "Énfasis",
};
export const fieldLabel = (key: string) => labels[key] ?? key.charAt(0).toUpperCase() + key.slice(1);

const allowedImages = /^image\/(jpeg|png|webp|avif)$/;
export async function readImage(file: File) {
  if (!allowedImages.test(file.type) || file.size > 24 * 1024 * 1024) {
    throw new Error("Elige una imagen JPG, PNG, WebP o AVIF de hasta 24 MB.");
  }
  const image = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("No se pudo leer la imagen."));
    reader.readAsDataURL(file);
  });
  const probe = new Image();
  probe.src = image;
  await probe.decode();
  return image;
}

export function saveFile(name: string, blob: Blob) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function reviewRecipe(recipe: EditorRecipe, inputs: EditorInputs) {
  const notes: { field: string; message: string; error?: boolean }[] = [];
  const used = new Set<string>();
  for (const [key, spec] of Object.entries(recipe.guide.images)) {
    if (!activeImage(inputs, key)) continue;
    const field = fieldLabel(key);
    const path = inputs.images[key];
    if (key !== "logo" && path === recipe.inputs.images[key]) {
      notes.push({ field, message: "Estás usando una imagen de ejemplo. Comprueba que corresponda al episodio." });
    }
    if (used.has(path)) notes.push({ field, message: "Se repite una imagen. Comprueba si necesitas dos tomas distintas." });
    used.add(path);
    const photo = new Image();
    photo.crossOrigin = "anonymous";
    photo.src = mediaUrl(path);
    try {
      await photo.decode();
    } catch {
      notes.push({ field, message: "No se pudo abrir la imagen.", error: true });
      continue;
    }
    const zoom = inputs.framing?.[key]?.zoom ?? 1;
    const [width, height] = spec.targetSizePx ?? [0, 0];
    if (photo.naturalWidth < width * zoom || photo.naturalHeight < height * zoom) {
      notes.push({ field, message: `La imagen mide ${photo.naturalWidth} × ${photo.naturalHeight} px. El encuadre recomienda al menos ${Math.ceil(width * zoom)} × ${Math.ceil(height * zoom)} px.` });
    }
    const scale = Math.min(1, 320 / Math.max(photo.naturalWidth, photo.naturalHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(photo.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(photo.naturalHeight * scale));
    const ctx = canvas.getContext("2d");
    if (!ctx) continue;
    ctx.drawImage(photo, 0, 0, canvas.width, canvas.height);
    try {
      const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
      let visible = false;
      let transparent = false;
      for (let i = 3; i < pixels.length && !(visible && transparent); i += 4) {
        visible ||= pixels[i] > 16;
        transparent ||= pixels[i] < 16;
      }
      if (!visible || (spec.requiresAlpha && !transparent)) {
        notes.push({ field, message: visible ? "Hace falta un recorte con transparencia real." : "La imagen está vacía.", error: true });
      } else if (!spec.requiresAlpha && transparent) {
        notes.push({ field, message: "Hay zonas transparentes. Revisa que la capa cubra el cuadro." });
      }
    } catch {
      notes.push({ field, message: "No se pudo comprobar el canal alfa." });
    }
  }
  for (const [key, spec] of Object.entries(recipe.guide.texts)) {
    if (!activeText(inputs, key)) continue;
    const value = inputs.texts[key] ?? "";
    const field = fieldLabel(key);
    if (!value.trim() && !spec.optional) notes.push({ field, message: "Completa este texto.", error: true });
    if (value.split("*").length % 2 === 0) notes.push({ field, message: "Falta cerrar el énfasis con un asterisco." });
    if (spec.suggestedMaxCharacters && [...value.replaceAll("*", "")].length > spec.suggestedMaxCharacters) {
      notes.push({ field, message: `Supera los ${spec.suggestedMaxCharacters} caracteres sugeridos. Revísalo a 320 px.` });
    }
    if (/\[[^\]]+\]/.test(value)) notes.push({ field, message: "Queda una variable entre corchetes." });
  }
  if (inputs.colors.text && inputs.colors.text === inputs.colors.accent) {
    notes.push({ field: "Colores", message: "Texto y acento coinciden. Comprueba el contraste." });
  }
  return notes;
}
