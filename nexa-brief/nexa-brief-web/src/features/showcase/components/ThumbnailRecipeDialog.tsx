"use client";

import { useQuery } from "@tanstack/react-query";
import { Braces, ChevronLeft, ChevronRight, Download, RotateCcw, X } from "lucide-react";
import { type MouseEvent, useEffect, useId, useRef, useState } from "react";
import { httpClient, resolveApiUrl } from "@/infrastructure/api/http-client";
import {
  activeImage, activeText, type CardRecipe, drawRecipe, type EditorInputs, type EditorRecipe,
  fieldLabel, libraryPath, readImage, reviewRecipe, saveFile,
} from "./thumbnail-editor";
import styles from "./ThumbnailRecipeDialog.module.css";

function useRecipe(id: string, enabled = true) {
  return useQuery({
    queryKey: ["thumbnail-editor", id],
    queryFn: ({ signal }) => httpClient<EditorRecipe>(`${libraryPath}/${id}/editor`, { signal }),
    enabled,
  });
}

const number = (card: CardRecipe) => String(card.number).padStart(2, "0");

function ImageCanvas({ canvas, card, small }: { canvas?: HTMLCanvasElement; card: CardRecipe; small: boolean }) {
  const host = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!host.current || !canvas) return;
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", card.name);
    host.current.replaceChildren(canvas);
    return () => canvas.remove();
  }, [canvas, card.name]);
  return (
    <div className={`${styles.canvas} ${small ? styles.small : ""}`}>
      <div ref={host} style={{ display: canvas ? "contents" : "none" }} />
      {!canvas && <img src={resolveApiUrl(card.preview_url)} alt={card.name} />}
    </div>
  );
}

function OriginalCanvas({ card, small }: { card: CardRecipe; small: boolean }) {
  const recipe = useRecipe(card.id);
  const [canvas, setCanvas] = useState<HTMLCanvasElement>();
  useEffect(() => {
    if (!recipe.data) return;
    let current = true;
    drawRecipe(recipe.data, recipe.data.inputs).then(
      (rendered) => { if (current) setCanvas(rendered); },
      () => { if (current) setCanvas(undefined); },
    );
    return () => { current = false; };
  }, [recipe.data]);
  return <ImageCanvas card={card} small={small} canvas={canvas} />;
}

function Guide({ recipe, cards }: { recipe: EditorRecipe; cards: CardRecipe[] }) {
  const { guide } = recipe;
  const alternative = cards.find(({ id }) => id === guide.decision?.alternative?.id);
  const line = (label: string, value?: string) => value && <p><strong>{label}</strong>{value}</p>;
  const [copied, setCopied] = useState("");
  return (
    <section className={styles.guide} aria-label="Guía del agente">
      {line("Diseño", guide.design && [guide.design, guide.origin?.name && `Adaptación de ${guide.origin.name}`].filter(Boolean).join(" · "))}
      {line("Variante", guide.variant && [guide.variant, guide.slug].filter(Boolean).join(" · "))}
      {line("Firma", guide.brand)}
      {Object.entries(guide.details ?? {}).map(([key, value]) => <div key={key}>{line(`Detalles · ${key}`, value)}</div>)}
      <h4>Antes de elegir</h4>
      {line("Requisito", guide.decision?.requirement)}
      {line("Cómo corregir la composición", guide.decision?.correction)}
      {line(alternative ? `Alternativa ${number(alternative)} · ${alternative.name}` : "Otra opción", guide.decision?.alternative?.condition)}
      <h4>Preparar cada imagen</h4>
      {guide.decision?.order && guide.decision.order.length > 1 && line("Orden de preparación", guide.decision.order.map(fieldLabel).join(" → "))}
      {(guide.decision?.order ?? Object.keys(guide.images)).map((key) => {
        const image = guide.images[key];
        if (!image) return null;
        const generation = image.generation;
        return (
          <article key={key}>
            <code>{image.variable ?? `inputs.images.${key}`}</code>
            <p>{image.requiresAlpha ? "Recorte con transparencia" : "Imagen completa"}{image.targetSizePx && ` · ${image.targetSizePx.join(" × ")} px`}</p>
            {line(generation?.name ?? "Procedencia", generation?.criterion)}
            {!!generation?.dependencies?.length && line("Prepara primero", generation.dependencies.map(fieldLabel).join(", "))}
            {generation?.instruction && (
              <details>
                <summary>{generation.allowGeneration ? "Ver instrucciones para generar" : "Ver cómo obtener el archivo"}</summary>
                <p>{generation.instruction}</p>
                <button className={styles.secondary} type="button" onClick={async (event) => {
                  const paragraph = event.currentTarget.previousElementSibling;
                  try {
                    await navigator.clipboard.writeText(generation.instruction ?? "");
                    setCopied(key);
                  } catch {
                    if (!paragraph) return;
                    const range = document.createRange();
                    range.selectNodeContents(paragraph);
                    const selection = window.getSelection();
                    selection?.removeAllRanges();
                    selection?.addRange(range);
                    setCopied(`selección-${key}`);
                  }
                }}>
                  {copied === key ? "Copiado" : copied === `selección-${key}` ? "Texto seleccionado · Ctrl+C" : "Copiar instrucciones"}
                </button>
              </details>
            )}
            <details>
              <summary>Buscar y encuadrar</summary>
              {line("Busca", image.search)}
              {line("Fondo", image.background)}
              {line("Encuadre", image.framing)}
              {line("Búsqueda sugerida", image.query)}
            </details>
            {image.mirrorHorizontal && line("Orientación", "La capa refleja el original horizontalmente.")}
            {line("Motivo de descarte", image.rejectIf)}
            {line("Corrección", generation?.correct)}
          </article>
        );
      })}
      <h4>Textos y longitud sugerida</h4>
      {Object.entries(guide.texts).map(([key, spec]) => <div key={key}>{line(fieldLabel(key), [spec.content, spec.suggestedMaxCharacters && `Hasta ${spec.suggestedMaxCharacters} caracteres.`].filter(Boolean).join(" "))}</div>)}
      <h4>Colores</h4>
      {Object.entries(guide.colors).map(([key, value]) => <div key={key}>{line(fieldLabel(key), value)}</div>)}
      <h4>Al adaptar el diseño</h4>
      {line("Adaptación", guide.adaptation)}
      {line("A 320 px", guide.checkAt320px)}
      {line("Si persiste el fallo", guide.decision?.onFailure)}
      {line("Antes de entregar", guide.decision?.finish)}
    </section>
  );
}

function Fields({ recipe, inputs, update, resetCounter, report }: {
  recipe: EditorRecipe;
  inputs: EditorInputs;
  update: (next: (current: EditorInputs) => EditorInputs) => void;
  resetCounter: number;
  report: (message: string) => void;
}) {
  const optionalHeadline = useRef(inputs.texts.headline || recipe.inputs.texts.headline);
  const imageReads = useRef(new Map<string, File>());
  useEffect(() => () => imageReads.current.clear(), []);
  const setText = (key: string, value: string) => update((current) => ({ ...current, texts: { ...current.texts, [key]: value } }));
  return (
    <>
      {inputs.brand && (
        <label className={styles.field}>Firma
          <select value={inputs.brand} onChange={(event) => {
            const brand = event.target.value as EditorInputs["brand"];
            update((current) => ({ ...current, brand }));
          }}>
            <option value="logo">Logo del canal</option><option value="text">Texto</option><option value="none">Sin marca</option>
          </select>
        </label>
      )}
      <h4>Textos</h4>
      {Object.entries(inputs.texts).filter(([key]) => activeText(inputs, key)).map(([key, value]) => (
        <label className={styles.field} key={key}>{fieldLabel(key)}
          <input name={key} value={value} maxLength={250} placeholder={recipe.guide.texts[key]?.optional ? "Opcional" : undefined} onChange={(event) => {
            if (key === "headline" && event.target.value.trim()) optionalHeadline.current = event.target.value;
            setText(key, event.target.value);
          }} />
        </label>
      ))}
      {recipe.guide.texts.headline?.optional && (
        <label className={styles.option}><input type="checkbox" checked={Boolean(inputs.texts.headline)} onChange={(event) => setText("headline", event.target.checked ? optionalHeadline.current || "" : "")} /> Mostrar titular</label>
      )}
      <p className={styles.help}>{recipe.guide.design === "Binary" ? "Binary usa blanco sobre negro. Revisa los dígitos a tamaño completo." : "Usa *palabras* para destacar un término."}</p>
      {Object.entries(recipe.guide.details ?? {}).map(([key, value]) => <label className={styles.option} key={key}>
        <input type="checkbox" checked={Boolean(inputs.details?.[key])} onChange={(event) => {
          const checked = event.target.checked;
          update((current) => ({ ...current, details: { ...current.details, [key]: checked } }));
        }} /> {value}
      </label>)}
      <h4>Colores recomendados</h4>
      {Object.entries(inputs.colors).map(([key, value]) => (
        <label className={styles.field} key={key}>{fieldLabel(key)}
          <input type="color" name={key} value={value} onChange={(event) => {
            const color = event.target.value;
            update((current) => ({ ...current, colors: { ...current.colors, [key]: color } }));
          }} />
        </label>
      ))}
      <button className={styles.secondary} type="button" onClick={() => update((current) => ({ ...current, colors: recipe.inputs.colors }))}>Restaurar solo la paleta</button>
      <h4>Imágenes</h4>
      {Object.keys(inputs.images).filter((key) => activeImage(inputs, key)).map((key) => {
        const guide = recipe.guide.images[key];
        const framing = inputs.framing?.[key];
        return (
          <div key={key}>
            <label className={styles.field}>{fieldLabel(key)}
              <input key={resetCounter} type="file" name={key} accept="image/jpeg,image/png,image/webp,image/avif" onChange={async (event) => {
                const file = event.target.files?.[0];
                if (!file) return;
                const field = event.currentTarget;
                imageReads.current.set(key, file);
                try {
                  const url = await readImage(file);
                  if (field.isConnected && imageReads.current.get(key) === file) {
                    report("");
                    update((current) => ({ ...current, images: { ...current.images, [key]: url } }));
                  }
                } catch (error) {
                  if (field.isConnected && imageReads.current.get(key) === file) {
                    field.value = "";
                    report(error instanceof Error ? error.message : "No se pudo abrir la imagen.");
                  }
                }
              }} />
            </label>
            {guide?.search && <p className={`${styles.help} ${styles.fileHelp}`}>{guide.requiresAlpha ? "Sin fondo · " : ""}{guide.search}</p>}
            {framing && (["x", "y", "zoom"] as const).map((axis) => {
              const zoom = axis === "zoom";
              const label = zoom ? "Zoom" : `Eje ${axis.toUpperCase()}`;
              return <label className={styles.framing} key={axis}>{label}
                <input type="range" aria-label={`${label} de la imagen ${fieldLabel(key)}`} min={zoom ? 1 : 0} max={zoom ? 3 : 100} step={zoom ? 0.01 : 1} value={framing[axis]} onChange={(event) => {
                  const value = Number(event.target.value);
                  update((current) => ({ ...current, framing: { ...current.framing, [key]: { ...current.framing?.[key] ?? framing, [axis]: value } } }));
                }} />
                <output>{zoom ? `${framing.zoom.toFixed(2)}×` : `${framing[axis]}%`}</output>
              </label>;
            })}
          </div>
        );
      })}
    </>
  );
}

interface Controls {
  card: CardRecipe;
  family: CardRecipe[];
  cards: CardRecipe[];
  categoryName: (id: string) => string;
  onSelect: (card: CardRecipe) => void;
  move: (step: number) => void;
  canMove: boolean;
  small: boolean;
  toggleSmall: () => void;
  guideTab: boolean;
  setGuideTab: (guide: boolean) => void;
}

function EditorContent({ recipe, draft, save, ...controls }: Controls & { recipe: EditorRecipe; draft?: EditorInputs; save: (inputs: EditorInputs) => void }) {
  const { card, family, cards, categoryName, onSelect, move, canMove, small, toggleSmall, guideTab, setGuideTab } = controls;
  const [inputs, setInputs] = useState(draft ?? recipe.inputs);
  const [rendered, setRendered] = useState<{ canvas: HTMLCanvasElement; inputs: EditorInputs }>();
  const [renderError, setRenderError] = useState("");
  const [notice, setNotice] = useState("");
  const [resetCounter, setResetCounter] = useState(0);
  const [compare, setCompare] = useState(false);
  const [review, setReview] = useState<{ inputs: EditorInputs; notes?: Awaited<ReturnType<typeof reviewRecipe>> }>();
  const draftRef = useRef(inputs);
  const base = family.find((row) => row.id === card.base_id && row.id !== card.id);
  function update(change: (current: EditorInputs) => EditorInputs) {
    const next = change(draftRef.current);
    draftRef.current = next;
    setInputs(next);
    save(next);
  }
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      drawRecipe(recipe, inputs).then((canvas) => {
        if (!current) return;
        setRenderError("");
        setRendered({ canvas, inputs });
      }, (error: unknown) => {
        if (current) setRenderError(error instanceof Error ? error.message : "No se pudo dibujar la miniatura.");
      });
    }, 100);
    return () => { current = false; clearTimeout(timer); };
  }, [recipe, inputs]);
  const exact = rendered?.inputs === inputs;
  const notes = review?.inputs === inputs ? review.notes : undefined;
  const checking = review?.inputs === inputs && !notes;
  const canvas = rendered?.canvas;
  const pairWarning = canvas?.dataset.avisoPareja;
  const lowerFirst = (value: string) => value.charAt(0).toLowerCase() + value.slice(1);
  async function check() {
    setReview({ inputs });
    try {
      const result = await reviewRecipe(recipe, inputs);
      setReview((current) => current?.inputs === inputs ? { inputs, notes: result } : current);
    } catch {
      setReview((current) => current?.inputs === inputs ? { inputs, notes: [{ field: "Recursos", message: "No se pudo completar la revisión.", error: true }] } : current);
    }
  }
  return (
    <>
      <div className={styles.body}>
        <section className={styles.preview} aria-label="Vista previa">
          {family.length > 1 && <div className={styles.branches} role="group" aria-label="Base y variantes de la plantilla">
            {family.map((row) => <button key={row.id} className={styles.secondary} type="button" aria-pressed={row.id === card.id} onClick={() => onSelect(row)}>{row.id === row.base_id ? "Base " : ""}{categoryName(row.category_id)} · {number(row)}</button>)}
          </div>}
          {!!recipe.examples?.length && <div className={styles.branches} aria-label="Ejemplos de esta composición">
            {recipe.examples.map((example) => <button className={styles.secondary} key={example.name} type="button" onClick={() => {
              update((current) => ({
                ...current,
                texts: { ...current.texts, ...example.inputs.texts },
                images: { ...current.images, ...example.inputs.images },
              }));
              setResetCounter((counter) => counter + 1);
            }}>{example.name}</button>)}
          </div>}
          <div className={compare && base ? styles.dual : undefined}>
            {compare && base && <OriginalCanvas card={base} small={small} />}
            <ImageCanvas card={card} small={small} canvas={canvas} />
          </div>
          {pairWarning && <p className={styles.warning} role="status">Una de las imágenes sigue usando la muestra. Comprueba que ambas cuenten la misma historia.</p>}
          <div className={styles.navigation}>
            <button className={styles.icon} type="button" aria-label="Anterior" disabled={!canMove} onClick={() => move(-1)}><ChevronLeft /></button>
            {base && <button className={styles.secondary} type="button" aria-pressed={compare} onClick={() => setCompare(!compare)}>{compare ? "Ver variante" : `Comparar con ${number(base)}`}</button>}
            <button className={styles.secondary} type="button" aria-pressed={small} onClick={toggleSmall}>{small ? "Ampliar" : "Ver a 320 px"}</button>
            <button className={styles.icon} type="button" aria-label="Siguiente" disabled={!canMove} onClick={() => move(1)}><ChevronRight /></button>
          </div>
          <div className={styles.review}>
            <button className={styles.secondary} type="button" disabled={checking} onClick={() => void check()}>Revisar imágenes y textos</button>
            {(checking || notes) && <div className={styles.diagnostics} role="status">
              {checking ? "Revisando archivos…" : <>
                <strong>{notes?.length ? `Errores técnicos · ${notes.filter((item) => item.error).length} Avisos · ${notes.filter((item) => !item.error).length}` : "Sin incidencias técnicas detectadas"}</strong>
                {notes?.map((item, index) => <p key={`${item.field}-${index}`}><strong>{item.error ? "Error" : "Aviso"} · {item.field} </strong>{item.message}</p>)}
                {recipe.guide.checkAt320px && <p>Revisión visual a 320 px. {recipe.guide.checkAt320px}</p>}
              </>}
            </div>}
          </div>
          <p className={styles.description}>{card.description}</p>
          <p><strong>Úsala si </strong>{lowerFirst(card.use_if)}</p>
          <p><strong>Evítala si </strong>{lowerFirst(card.avoid_if)}</p>
        </section>
        <section className={styles.settings} aria-label="Ajustes del editor">
          <div className={styles.modes}>
            <button type="button" aria-pressed={!guideTab} onClick={() => setGuideTab(false)}>Personalizar</button>
            <button type="button" aria-pressed={guideTab} onClick={() => setGuideTab(true)}>Guía del agente</button>
            {!guideTab && <button className={styles.icon} type="button" aria-label="Restablecer" title="Restablecer los datos de ejemplo" onClick={() => {
              update(() => recipe.inputs);
              setResetCounter((counter) => counter + 1);
              setNotice("");
            }}><RotateCcw /></button>}
          </div>
          <div hidden={guideTab}><Fields key={resetCounter} recipe={recipe} inputs={inputs} update={update} resetCounter={resetCounter} report={setNotice} /></div>
          {guideTab && <Guide recipe={recipe} cards={cards} />}
          {(notice || renderError) && <p className={styles.error} role="alert">{notice || renderError}</p>}
        </section>
      </div>
      <footer className={styles.footer}>
        <button type="button" disabled={!exact} onClick={() => saveFile(`${card.id}-datos.json`, new Blob([JSON.stringify({
          ...inputs, revision: new URL(card.preview_url, window.location.href).searchParams.get("v"), guide: recipe.guide,
        }, null, 2)], { type: "application/json" }))}><Braces /> Descargar JSON</button>
        <button className={styles.primary} type="button" disabled={!exact} onClick={() => canvas?.toBlob((blob) => {
          if (blob) saveFile(`${card.id}.png`, blob);
          else setNotice("No se pudo guardar la imagen.");
        }, "image/png")}><Download /> Descargar PNG</button>
      </footer>
    </>
  );
}

export function ThumbnailRecipeDialog({ card, family, cards, visible, categoryName, onSelect, onClose, drafts }: Pick<Controls, "card" | "family" | "cards" | "categoryName" | "onSelect"> & {
  visible: CardRecipe[];
  onClose: () => void;
  drafts: Map<string, EditorInputs>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useId();
  const [small, setSmall] = useState(false);
  const [guideTab, setGuideTab] = useState(false);
  const recipe = useRecipe(card.id);
  useEffect(() => {
    dialog.current?.showModal();
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { document.body.style.overflow = previous; };
  }, []);
  function move(step: number) {
    if (visible.length < 2) return;
    const exact = visible.findIndex(({ id }) => id === card.id);
    const index = exact >= 0 ? exact : visible.findIndex(({ base_id }) => base_id === card.base_id);
    onSelect(visible[index < 0 ? 0 : (index + step + visible.length) % visible.length]);
  }
  function backdrop(event: MouseEvent<HTMLDialogElement>) {
    if (event.target !== event.currentTarget) return;
    const box = event.currentTarget.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) {
      event.currentTarget.close();
    }
  }
  return (
    <dialog ref={dialog} className={styles.dialog} aria-labelledby={title}
      onClose={onClose} onClick={backdrop} onKeyDown={(event) => {
        if (event.altKey || event.ctrlKey || event.metaKey || !(event.target instanceof HTMLElement) ||
            event.target.closest("input,select,textarea,[contenteditable]")) return;
        if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
        event.preventDefault();
        move(event.key === "ArrowLeft" ? -1 : 1);
      }}>
      <div className={styles.header}>
        <span className={styles.number}>{number(card)}</span>
        <h2 id={title}>{card.name}</h2>
        <span className={styles.format}>{card.format}</span>
        <button className={`${styles.icon} ${styles.close}`} type="button" aria-label="Cerrar" onClick={() => dialog.current?.close()}><X /></button>
      </div>
      {recipe.data?.renderer === "rough-tabloid" ? (
        <div className={styles.body}>
          <div className={styles.preview}>
            <ImageCanvas card={card} small={small} />
            <button className={styles.secondary} type="button" onClick={() => setSmall(!small)}>
              {small ? "Ampliar" : "Ver a 320 px"}
            </button>
          </div>
          <Guide recipe={recipe.data} cards={cards} />
        </div>
      ) : recipe.data ? <EditorContent key={card.id} recipe={recipe.data} card={card} family={family} cards={cards}
        categoryName={categoryName} onSelect={onSelect} move={move} canMove={visible.length > 1} small={small}
        toggleSmall={() => setSmall(!small)} guideTab={guideTab} setGuideTab={setGuideTab} draft={drafts.get(card.id)}
        save={(inputs) => drafts.set(card.id, inputs)} /> : <div className={styles.body}>
        <div className={styles.preview}><ImageCanvas card={card} small={small} /></div>
        <div className={styles.settings}>
          {recipe.isError ? <div role="alert">No se pudo cargar la receta. <button type="button" onClick={() => void recipe.refetch()}>Reintentar</button></div> : <p role="status">Cargando editor…</p>}
        </div>
      </div>}
    </dialog>
  );
}
