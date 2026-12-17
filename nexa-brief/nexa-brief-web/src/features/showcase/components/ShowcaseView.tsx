"use client";

import { FlaskConical, Layers3, Monitor, Search, Smartphone } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useCategories } from "@/features/categories/hooks/useCategories";
import { SamplesSection } from "@/features/samples/components/SamplesSection";
import { resolveApiUrl } from "@/infrastructure/api/http-client";
import { Button } from "@/shared/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/shared/components/ui/dialog";
import { Input } from "@/shared/components/ui/input";
import { safeShowcaseUrl, type ShowcaseDesign } from "../api/standard-showcase-repository";
import { useStandardShowcase } from "../hooks/useStandardShowcase";
import { catalogFilters, entryType, entryTypeLabels } from "../lib/catalog-filters";
import { ShowcaseStyleContext, ShowcaseStyleControlsContext, type ShowcaseStyles } from "../lib/showcase-style";
import { CatalogFilterButtons, filterChip as chip } from "./CatalogFilterButtons";
import { LegacyShowcaseView } from "./LegacyShowcaseView";
import { StandardShowcaseCatalog } from "./StandardShowcaseCatalog";
import { ThumbnailLibrary } from "./ThumbnailLibrary";

type Section = "produccion" | "prueba" | "library" | "thumbnails" | "samples";

function displayDesignId(design: ShowcaseDesign): string {
  // This promoted demo retains its original internal ID; keep its public name
  // stable even if its associated episodes are added or reordered.
  if (design.id === "sandbox-a476d9552a6cf43f01c78eb8") return "resumen-geopolitico-demo";
  if (design.family === "sandbox") {
    return design.episodes?.[0]?.id ?? design.name;
  }
  return design.id;
}

export function ShowcaseView() {
  const [section, setSection] = useState<Section>("produccion");
  const autoSectionResolved = useRef(false);
  const [chosen, setChosen] = useState("rough");
  const [search, setSearch] = useState("");
  const [tag, setTag] = useState("");
  const [recipeDesign, setRecipeDesign] = useState("");
  const [type, setType] = useState("");
  const [expandedTags, setExpandedTags] = useState(false);
  const [format, setFormat] = useState<"9x16" | "16x9">("16x9");
  const [estilo, setEstilo] = useState("");
  const [styles, setStyles] = useState<ShowcaseStyles>({ default: null, styles: [] });
  const [promotionMessage, setPromotionMessage] = useState("");
  const [promotionOpen, setPromotionOpen] = useState(false);
  const [promotionCategory, setPromotionCategory] = useState("");
  const [promotionShared, setPromotionShared] = useState<string[]>([]);
  const categoryQuery = useCategories();
  const promotionCategories = (categoryQuery.data ?? []).filter((node) => node.engine === "explainer_kit");
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const target = params.get("design");
    if (params.get("section") === "thumbnails") {
      autoSectionResolved.current = true;
      setSection("thumbnails");
      return;
    }
    if (target && /^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$/.test(target)) {
      setChosen(target);
      if (params.has("section")) {
        setSection(params.get("section") === "produccion" ? "produccion" : "prueba");
      }
    }
  }, []);
  const base = useStandardShowcase("");
  useEffect(() => {
    if (autoSectionResolved.current) return;
    const params = new URLSearchParams(window.location.search);
    const target = params.get("design");
    if (!target) {
      autoSectionResolved.current = true;
      return;
    }
    const requested = base.designs.data?.designs.find((value) => value.id === target);
    if (requested) {
      autoSectionResolved.current = true;
      const resolved = requested.state === "produccion" ? "produccion" : "prueba";
      setSection(resolved);
      params.set("section", resolved);
      window.history.replaceState(null, "", `${window.location.pathname}?${params}`);
    }
  }, [base.designs.data]);
  const designs = base.designs.data?.designs ?? [];
  const filtered = designs.filter((design) => design.state === section);
  const design = filtered.find((value) => value.id === chosen) ?? filtered[0];
  const activePromotionCategory = promotionCategory || design?.category_path || promotionCategories.find((node) => node.id.replaceAll("_", "") === design?.category)?.path || promotionCategories[0]?.path || "";
  const { catalog, promote } = useStandardShowcase(design?.id ?? "", estilo, format);
  const designId = design?.id ?? "";
  const recipeCategory = design
    ? (design.category_path || promotionCategories.find((node) => node.id.replaceAll("_", "") === design.category.replaceAll("_", ""))?.id || design.category).split("/")[0]
    : "";
  const offersRecipes = design?.state === "produccion" &&
    !["nodemotion", "nodeactualidad", "nodenews"].includes(recipeCategory.replaceAll("_", "").toLowerCase());
  useEffect(() => {
    // Estilos visuales que la API ofrece para este diseño (si no ofrece ninguno, no se muestra el selector).
    setEstilo("");
    setStyles({ default: null, styles: [] });
    if (!designId) return;
    const controller = new AbortController();
    fetch(resolveApiUrl(`/api/v1/showcase/designs/${encodeURIComponent(designId)}/styles`), {
      signal: controller.signal,
      credentials: "same-origin",
    })
      .then((response) => (response.ok ? response.json() : null))
      .then((value: ShowcaseStyles | null) => {
        if (value && Array.isArray(value.styles)) { setStyles(value); setEstilo(value.default ?? ""); }
      })
      .catch(() => undefined);
    return () => controller.abort();
  }, [designId]);
  // PROTOTIPO exposes reusable components and sketches; its old scene examples
  // remain available in the catalog but do not add duplicate cards or filters.
  const all = (catalog.data?.entries ?? []).filter(
    (entry) => design?.id !== "rough" || entryType(entry) !== "example",
  );
  const types = Object.entries(entryTypeLabels)
    .map(([id, label]) => ({
      id,
      label,
      count: all.filter((entry) => entryType(entry) === id).length,
    }))
    .filter((option) => option.count > 0);
  const typed = all.filter((entry) => !type || entryType(entry) === type);
  const tags = catalogFilters(catalog.data, typed);
  const selectedGroup = tags.find((group) => group.id === tag);
  const visibleTags = expandedTags
    ? tags
    : tags.filter((value, index) => index < 10 || value.id === tag);
  const entries = typed.filter(
    (entry) =>
      (!selectedGroup || selectedGroup.entryIds.has(entry.id)) &&
      [entry.label, entry.name, entry.summary, entry.family, ...(entry.tags ?? [])]
        .join(" ")
        .toLocaleLowerCase()
        .includes(search.trim().toLocaleLowerCase()),
  );

  function selectSection(value: Section) {
    setSection(value);
    const params = new URLSearchParams(window.location.search);
    if (value === "thumbnails") {
      params.set("section", value);
      params.delete("design");
    } else if (params.get("section") === "thumbnails") {
      params.delete("section");
    }
    const query = params.toString();
    window.history.replaceState(null, "", window.location.pathname + (query ? `?${query}` : ""));
    setSearch("");
    setTag("");
    setType("");
    setExpandedTags(false);
    setPromotionMessage("");
    promote.reset();
  }

  return (
    <main className="mx-auto w-full max-w-[1440px] space-y-6 px-4 pb-10 pt-24 sm:px-6">
      <header>
        <h1 className="text-3xl font-bold tracking-tight text-nb-ink">Biblioteca de componentes</h1>
        <p className="mt-2 text-sm text-nb-ink-soft">
          Elige un diseño y explora sus componentes, personajes y escenarios.
        </p>
      </header>
      <section
        aria-label="Seleccionar diseño"
        className="space-y-4 rounded-2xl border border-nb-line bg-nb-surface p-4 sm:p-5"
      >
        <nav aria-label="Origen del diseño" className="flex flex-wrap gap-2">
          {(
            [
              ["produccion", "Producción", Layers3],
              ["prueba", "Sandbox", FlaskConical],
            ] as const
          ).map(([value, label, Icon]) => (
            <button
              key={value}
              type="button"
              aria-pressed={section === value}
              onClick={() => selectSection(value)}
              className={`${chip} inline-flex items-center gap-2 px-4 py-2 text-sm`}
            >
              <Icon aria-hidden className="size-4" />
              {label}
              <span className="opacity-65">
                {designs.filter((item) => item.state === value).length}
              </span>
            </button>
          ))}
          <div className="ml-auto flex flex-wrap gap-2">
            <button
              type="button"
              aria-pressed={section === "library"}
              onClick={() => selectSection("library")}
              className={chip}
            >
              Componentes de videos
            </button>
            <button
              type="button"
              aria-pressed={section === "thumbnails"}
              onClick={() => selectSection("thumbnails")}
              className={chip}
            >
              Miniaturas
            </button>
            <button
              type="button"
              aria-pressed={section === "samples"}
              onClick={() => selectSection("samples")}
              className={chip}
            >
              Muestras
            </button>
          </div>
        </nav>
        {section !== "thumbnails" && base.designs.isPending && (
          <p role="status" className="text-sm text-nb-ink-soft">
            Cargando diseños…
          </p>
        )}
        {section !== "thumbnails" && base.designs.isError && (
          <div className="space-y-2">
            <p role="alert" className="text-sm">
              No se pudieron cargar los diseños: {base.designs.error.message}
            </p>
            <Button variant="outline" size="sm" onClick={() => void base.designs.refetch()}>
              Reintentar
            </Button>
          </div>
        )}
        {(section === "produccion" || section === "prueba") && base.designs.isSuccess && (
          <fieldset
            aria-label={section === "produccion" ? "Diseños de producción" : "Diseños Sandbox"}
          >
            <legend className="sr-only">Diseños disponibles</legend>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5 xl:grid-cols-6">
              {filtered.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  aria-pressed={item.id === design?.id}
                  onClick={() => {
                    setChosen(item.id);
                    setTag("");
                    setType("");
                    setExpandedTags(false);
                    setSearch("");
                    setPromotionMessage("");
                    setPromotionCategory("");
                    setPromotionShared([]);
                    promote.reset();
                  }}
                  className="min-w-0 rounded-xl border border-nb-line bg-background px-3 py-2.5 text-left text-nb-ink transition-colors hover:bg-nb-bg-2 aria-pressed:border-nb-ink aria-pressed:bg-nb-ink aria-pressed:text-white focus-visible:outline-2 focus-visible:outline-offset-2"
                >
                  <span className="block truncate text-xs font-semibold max-sm:text-[0.94875rem]">{item.name}</span>
                  <span className="mt-1 block truncate text-[11px] opacity-65 max-sm:text-[0.831875rem]">
                    {displayDesignId(item)} · {item.category.replace(/^node_?/, "Node ")}
                  </span>
                </button>
              ))}
            </div>
            {!filtered.length && (
              <p role="status" className="text-sm text-nb-ink-soft">
                No hay diseños en esta sección.
              </p>
            )}
          </fieldset>
        )}
      </section>
      {section === "library" ? (
        <LegacyShowcaseView />
      ) : section === "thumbnails" ? (
        <ThumbnailLibrary />
      ) : section === "samples" ? (
        <SamplesSection />
      ) : (
        design && (
          <>
            <section
              aria-label="Información del diseño"
              className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-nb-line bg-nb-surface p-4 sm:p-5"
            >
              <div className="min-w-0">
                <h2 className="text-base font-semibold text-nb-ink max-sm:text-[1.265rem]">
                  {design.name}{" "}
                  <span className="font-normal text-nb-ink-soft">· {design.description}</span>
                </h2>
                <p className="mt-1 text-xs text-nb-ink-soft max-sm:text-[0.9075rem]">
                  {design.state === "produccion" ? "Producción" : "Sandbox"} · {displayDesignId(design)} · {design.category.replace(/^node_?/, "Node ")} ·{" "}
                  <span className="max-sm:text-[0.94875rem]">{all.length}</span> entradas disponibles
                </p>
                {design.category_path && (
                  <p className="mt-1 text-xs text-nb-ink-soft max-sm:text-[0.9075rem]">
                    Principal: {promotionCategories.find((node) => node.path === design.category_path)?.displayName ?? design.category_path}
                    {(design.shared_categories ?? []).length > 0 && ` · Compartido: ${(design.shared_categories ?? []).map((path) => promotionCategories.find((node) => node.path === path)?.displayName ?? path).join(", ")}`}
                  </p>
                )}
                {design.episodes?.length > 0 && (
                  <details className="mt-2 text-xs text-nb-ink-soft max-sm:text-[0.9075rem]">
                    <summary className="cursor-pointer">
                      <span className="max-sm:text-[0.94875rem]">{design.episodes.length}</span> videos con este diseño
                    </summary>
                    <ul className="mt-2 flex flex-wrap gap-2">
                      {design.episodes.map((episode) => {
                        const path = safeShowcaseUrl(episode.preview_url);
                        return (
                          <li key={episode.id}>
                            {path ? (
                              <a
                                className="underline"
                                href={resolveApiUrl(path)}
                                target="_blank"
                                rel="noreferrer"
                              >
                                {episode.title}
                              </a>
                            ) : (
                              episode.title
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </details>
                )}
              </div>
              {(design.state === "prueba" || design.can_share_categories) && (
                <div className="space-y-1">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={(design.state === "prueba" && !design.promotable) || promote.isPending}
                    onClick={() => {
                      setPromotionCategory(design.category_path ?? activePromotionCategory);
                      setPromotionShared(design.shared_categories ?? []);
                      setPromotionOpen(true);
                    }}
                  >
                    {promote.isPending ? "Guardando…" : design.state === "produccion" ? "Compartir diseño" : "Pasar a producción"}
                  </Button>
                  {design.state === "prueba" && !design.promotable && design.promote_blocker && (
                    <p className="max-w-sm text-xs text-nb-ink-soft">{design.promote_blocker}</p>
                  )}
                  <Dialog open={promotionOpen} onOpenChange={setPromotionOpen}>
                    <DialogContent>
                      <DialogHeader>
                        <DialogTitle>{design.state === "produccion" ? `Compartir ${design.name}` : `¿Pasar ${design.name} a producción?`}</DialogTitle>
                        <DialogDescription>
                          {design.state === "produccion"
                            ? "La demo principal y el diseño estarán disponibles como referencia en las categorías seleccionadas."
                            : "Se verificará la ubicación de la demo principal y de su motor compartido para dejarlos en producción. Los videos derivados conservan su ubicación."}
                        </DialogDescription>
                      </DialogHeader>
                      <div className="space-y-3">
                        <label htmlFor="showcase-promotion-category" className="block text-sm font-semibold">Categoría principal</label>
                        <select id="showcase-promotion-category" disabled={design.state === "produccion"} className="w-full rounded-lg border border-nb-line bg-nb-surface p-2 text-sm" value={activePromotionCategory} onChange={(event) => {
                          const value = event.target.value;
                          setPromotionCategory(value);
                          setPromotionShared((current) => current.filter((path) => path !== value));
                        }}>
                          {promotionCategories.map((node) => <option key={node.path} value={node.path}>{node.displayName}</option>)}
                        </select>
                        <fieldset><legend className="text-sm font-semibold">Compartir con otras categorías</legend>
                          <p className="my-2 text-xs text-nb-mute">Se conserva una sola definición del diseño.</p>
                          <div className="grid max-h-40 grid-cols-2 gap-2 overflow-auto">{promotionCategories.filter((node) => node.path !== activePromotionCategory).map((node) => <label key={node.path} className="flex items-center gap-2 text-sm">
                            <input type="checkbox" checked={promotionShared.includes(node.path)} onChange={(event) => setPromotionShared((current) => event.target.checked ? [...current, node.path] : current.filter((path) => path !== node.path))} />{node.displayName}
                          </label>)}</div>
                        </fieldset>
                      </div>
                      {promote.isError && (
                        <p role="alert">{design.state === "produccion" ? "No se pudieron guardar las referencias" : "No se pudo pasar a producción"}: {promote.error.message}</p>
                      )}
                      <DialogFooter>
                        <Button
                          variant="outline"
                          disabled={promote.isPending}
                          onClick={() => setPromotionOpen(false)}
                        >
                          Cancelar
                        </Button>
                        <Button
                          disabled={promote.isPending || !activePromotionCategory || categoryQuery.isError}
                          onClick={() =>
                            promote.mutate({ id: design.id, category: activePromotionCategory, sharedCategories: promotionShared }, {
                              onSuccess: () => {
                                setPromotionOpen(false);
                                setChosen(design.id);
                                setSection("produccion");
                                const params = new URLSearchParams(window.location.search);
                                params.set("design", design.id);
                                params.set("section", "produccion");
                                window.history.replaceState(null, "", `${window.location.pathname}?${params}`);
                                setPromotionMessage(design.state === "produccion" ? `Referencias de ${design.name} guardadas.` : `Diseño ${design.name} pasado a producción.`);
                              },
                            })
                          }
                        >
                          {design.state === "produccion" ? "Guardar referencias" : "Confirmar"}
                        </Button>
                      </DialogFooter>
                    </DialogContent>
                  </Dialog>
                </div>
              )}
            </section>
            {promotionMessage && (
              <p role="status" className="text-sm">
                {promotionMessage}
              </p>
            )}
            {!promotionOpen && promote.isError && (
              <p role="alert">{design.state === "produccion" ? "No se pudieron guardar las referencias" : "No se pudo pasar a producción"}: {promote.error.message}</p>
            )}
            <section
              aria-label="Filtros de componentes"
              className="space-y-4 rounded-2xl border border-nb-line bg-nb-surface p-4 sm:p-5"
            >
              <div className="flex flex-wrap items-center gap-3">
                <div className="relative min-w-48 flex-1">
                  <Search aria-hidden className="absolute left-3 top-3 size-4 text-nb-mute" />
                  <Input
                    type="search"
                    aria-label="Buscar componentes"
                    placeholder="Buscar por nombre, etiqueta o componente…"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    className="h-10 bg-background pl-9"
                  />
                </div>
                <fieldset
                  aria-label="Formato de vista previa"
                  className="flex shrink-0 gap-1 rounded-lg border border-nb-line bg-background p-1"
                >
                  <legend className="sr-only">Formato de vista previa</legend>
                  {(
                    [
                      ["9x16", "9:16", Smartphone],
                      ["16x9", "16:9", Monitor],
                    ] as const
                  ).map(([value, label, Icon]) => (
                    <button
                      key={value}
                      type="button"
                      aria-pressed={format === value}
                      className="inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-xs font-medium max-sm:text-[0.9075rem] aria-pressed:bg-nb-ink aria-pressed:text-white"
                      onClick={() => setFormat(value)}
                    >
                      <Icon aria-hidden className="size-3.5" />
                      {label}
                    </button>
                  ))}
                </fieldset>
                <p role="status" className="text-xs text-nb-ink-soft max-sm:text-[0.9075rem]">
                  <span className="max-sm:text-[0.94875rem]">{entries.length}</span> de <span className="max-sm:text-[0.94875rem]">{all.length}</span> entradas
                </p>
              </div>
              {all.length > 0 && (
                <CatalogFilterButtons
                  label="Mostrar"
                  options={[{ id: "", label: "Todos", count: all.length }, ...types]}
                  value={type}
                  onChange={(value) => {
                    setType(value);
                    setTag("");
                    setExpandedTags(false);
                  }}
                >
                  {styles.styles.length > 0 && (
                    <span
                      role="group"
                      aria-label="Estilo"
                      className="ml-auto flex flex-wrap items-center gap-1.5"
                    >
                      <span
                        aria-hidden
                        className="mr-1 text-[11px] font-medium uppercase text-nb-mute max-sm:text-[0.831875rem]"
                      >
                        Estilo
                      </span>
                      {styles.styles.map((style) => (
                        <button
                          key={style.id}
                          type="button"
                          title={style.idea}
                          className={chip}
                          aria-pressed={(estilo || styles.default) === style.id}
                          onClick={() => setEstilo(style.id)}
                        >
                          {style.name}
                        </button>
                      ))}
                    </span>
                  )}
                </CatalogFilterButtons>
              )}
              {tags.length > 0 && (
                <CatalogFilterButtons
                  label="Categorías"
                  options={[
                    { id: "", label: "Todas", count: typed.length },
                    ...visibleTags.map((group) => ({
                      id: group.id,
                      label: group.label,
                      count: group.entryIds.size,
                    })),
                  ]}
                  value={selectedGroup?.id ?? ""}
                  onChange={setTag}
                >
                  {tags.length > 10 && (
                    <button
                      type="button"
                      className={`${chip} text-nb-ink-soft`}
                      aria-expanded={expandedTags}
                      onClick={() => setExpandedTags((value) => !value)}
                    >
                      {expandedTags ? "Menos categorías" : `Más categorías (${tags.length})`}
                    </button>
                  )}
                </CatalogFilterButtons>
              )}
            </section>
            {offersRecipes && (
              <div className="space-y-3">
                <Button type="button" variant="outline" aria-expanded={recipeDesign === design.id || tag === "youtube-covers"}
                  onClick={() => {
                    if (tag === "youtube-covers") setTag("");
                    setRecipeDesign(recipeDesign === design.id || tag === "youtube-covers" ? "" : design.id);
                  }}>
                  Miniaturas de la plantilla
                </Button>
                {(recipeDesign === design.id || tag === "youtube-covers") && (
                  <ThumbnailLibrary key={design.id} scope={{ category: recipeCategory, design: design.id }} />
                )}
              </div>
            )}
            {catalog.isPending ? (
              <p role="status" className="p-6 text-sm text-nb-ink-soft">
                Cargando componentes…
              </p>
            ) : catalog.isError ? (
              <div className="space-y-3 rounded-2xl border border-nb-line p-6">
                <p role="alert">No se pudo cargar el catálogo: {catalog.error.message}</p>
                <Button variant="outline" onClick={() => void catalog.refetch()}>
                  Reintentar
                </Button>
              </div>
            ) : all.length === 0 && design.family === "sandbox" ? (
              <p
                role="status"
                className="rounded-2xl border border-nb-line bg-nb-surface p-6 text-sm text-nb-ink-soft"
              >
                Este proyecto todavía no tiene componentes individuales declarados. Puedes seguir
                preparando su plantilla en Sandbox.
              </p>
            ) : (
              <ShowcaseStyleContext.Provider value={estilo}>
              <ShowcaseStyleControlsContext.Provider value={{ styles: styles.styles, value: estilo, onChange: setEstilo }}>
                <StandardShowcaseCatalog
                  key={`${design.id}:${format}`}
                  design={design}
                  entries={entries}
                  catalogEntries={all}
                  format={format}
                />
              </ShowcaseStyleControlsContext.Provider>
              </ShowcaseStyleContext.Provider>
            )}
          </>
        )
      )}
    </main>
  );
}
