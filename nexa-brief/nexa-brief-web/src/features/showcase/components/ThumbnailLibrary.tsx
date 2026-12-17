"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Maximize2, Search } from "lucide-react";
import { type ReactNode, useRef, useState } from "react";
import { httpClient, resolveApiUrl } from "@/infrastructure/api/http-client";
import { filterChip } from "./CatalogFilterButtons";
import { ThumbnailRecipeDialog } from "./ThumbnailRecipeDialog";
import { type CardRecipe as Recipe, type EditorInputs, libraryPath } from "./thumbnail-editor";

interface Category {
  id: string;
  name: string;
  designs: { id: string; name: string }[];
}

interface Catalog {
  recipes: Recipe[];
  categories?: Category[];
  category_id?: string;
  preferred_recipe_ids?: string[];
  option_count?: number;
}

type DesignScope = { category: string; design: string };
function ThumbnailCard({
  recipe,
  variants,
  onOpen,
}: {
  recipe: Recipe;
  variants: number;
  onOpen: () => void;
}) {
  const vertical = recipe.format === "9:16";
  return (
    <button
      type="button"
      onClick={onOpen}
      className="group min-w-0 overflow-hidden rounded-xl border border-zinc-800 bg-zinc-900 text-left transition-colors hover:border-zinc-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-400"
    >
      <img
        src={resolveApiUrl(recipe.preview_url)}
        alt={recipe.name}
        className={`block w-full bg-zinc-800 object-cover ${vertical ? "aspect-[9/16]" : "aspect-video"}`}
        width={vertical ? 360 : 640}
        height={vertical ? 640 : 360}
        loading="lazy"
        decoding="async"
      />
      <span className="flex min-h-14 items-center gap-2 px-3 text-sm">
        <span className="rounded border border-zinc-700 px-1.5 font-mono text-xs text-zinc-300">
          {String(recipe.number).padStart(2, "0")}
        </span>
        <span className="flex-1 truncate">{recipe.name}</span>
        {variants > 0 && (
          <span className="rounded bg-zinc-800 px-1.5 text-xs text-zinc-300">{variants} var.</span>
        )}
        <Maximize2 aria-hidden className="size-4 shrink-0 text-zinc-400" />
      </span>
    </button>
  );
}

export function ThumbnailLibrary({ scope }: { scope?: DesignScope } = {}) {
  const client = useQueryClient();
  const path = scope
    ? `${libraryPath}/designs/${encodeURIComponent(scope.category)}/${encodeURIComponent(scope.design)}`
    : libraryPath;
  const queryKey = ["thumbnail-library", path];
  const query = useQuery({
    queryKey,
    queryFn: ({ signal }) => httpClient<Catalog>(path, { signal }),
    staleTime: 5 * 60 * 1000,
  });
  const [view, setView] = useState("home");
  const [design, setDesign] = useState("");
  const [format, setFormat] = useState(scope ? "16:9" : "");
  const [search, setSearch] = useState("");
  const [active, setActive] = useState<Recipe | null>(null);
  const drafts = useRef(new Map<string, EditorInputs>());
  const [preferenceDraft, setPreferenceDraft] = useState<string[] | null>(null);
  const preferenceIds = preferenceDraft ?? query.data?.preferred_recipe_ids ?? [];
  const savePreferences = useMutation({
    mutationFn: (ids: string[]) => httpClient<Catalog>(path, {
      method: "PUT",
      body: { preferred_recipe_ids: ids },
    }),
    onSuccess: (data) => {
      client.setQueryData(queryKey, data);
      setPreferenceDraft(null);
    },
  });
  const recipes = query.data?.recipes ?? [];
  const categories = query.data?.categories ?? [];
  const category = categories.find((item) => item.id === view);
  const matches = (recipe: Recipe) =>
    (!format || recipe.format === format) &&
    `${recipe.name} ${recipe.family} ${recipe.description}`
      .toLocaleLowerCase()
      .includes(search.trim().toLocaleLowerCase());
  const own = recipes.filter(
    (recipe) =>
      (!category ||
        (recipe.category_id === category.id &&
          (!design || !recipe.design_id || recipe.design_id === design))) &&
      (scope ? recipe.category_id === query.data?.category_id : view !== "home" || recipe.id === recipe.base_id),
  );
  const shared =
    (scope || (category && own.length === 0))
      ? recipes.filter((recipe) => recipe.shared && recipe.id === recipe.base_id && !own.includes(recipe))
      : [];
  const visible = [...own, ...shared].filter(matches);
  const variants = active ? recipes.filter((recipe) => recipe.base_id === active.base_id) : [];

  function selectView(next: string) {
    setView(next);
    setDesign("");
  }

  function renderGrid(value: string, className: string, items = visible): ReactNode {
    const group = items.filter((recipe) => recipe.format === value);
    if (group.length === 0) return null;
    return (
      <div className={className}>
        {group.map((recipe) => (
          <ThumbnailCard
            key={recipe.id}
            recipe={recipe}
            variants={
              recipe.id === recipe.base_id
                ? recipes.filter((other) => other.base_id === recipe.id && other.id !== recipe.id)
                    .length
                : 0
            }
            onOpen={() => setActive(recipe)}
          />
        ))}
      </div>
    );
  }

  return (
    <section
      aria-label="Biblioteca de miniaturas"
      className="space-y-5 rounded-2xl bg-zinc-950 p-4 text-zinc-100 sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2 className="text-2xl font-semibold tracking-tight">
          {scope ? "Miniaturas de la plantilla" : "Biblioteca de miniaturas"}
        </h2>
        <label className="flex items-center gap-2 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2">
          <Search aria-hidden className="size-4" />
          <input
            type="search"
            aria-label="Buscar miniaturas"
            placeholder="Buscar miniaturas…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="min-w-0 bg-transparent outline-none focus-visible:ring-2 focus-visible:ring-red-400"
          />
        </label>
      </div>

      {!scope && <nav
        aria-label="Categorías de miniaturas"
        className="flex flex-wrap gap-x-5 gap-y-2 border-b border-zinc-800"
      >
        {[
          {
            id: "home",
            name: "Inicio",
            count: recipes.filter((item) => item.id === item.base_id).length,
          },
          { id: "all", name: "Composiciones", count: recipes.length },
          ...categories.map((item) => ({
            id: item.id,
            name: item.name,
            count: recipes.filter((recipe) => recipe.category_id === item.id).length,
          })),
        ].map((item) => (
          <button
            key={item.id}
            type="button"
            aria-pressed={view === item.id}
            onClick={() => selectView(item.id)}
            className="border-b-2 border-transparent px-1 pb-2 text-sm text-zinc-300 aria-pressed:border-red-500 aria-pressed:text-white"
          >
            {item.name}{" "}
            {item.count > 0 && (
              <span className="ml-1 rounded bg-zinc-800 px-1.5 py-0.5 text-xs">{item.count}</span>
            )}
          </button>
        ))}
      </nav>}
      {!scope && <div className="flex flex-wrap items-center justify-between gap-3">
        <fieldset className="flex flex-wrap gap-2">
          <legend className="sr-only">Formato de las miniaturas</legend>
          {[
            ["", "Todas"],
            ["16:9", "Horizontales"],
            ["9:16", "Verticales"],
          ].map(([value, label]) => (
            <button
              key={label}
              type="button"
              aria-pressed={format === value}
              onClick={() => setFormat(value)}
              className="rounded-full border border-zinc-700 px-3 py-1 text-sm aria-pressed:bg-zinc-100 aria-pressed:text-zinc-900"
            >
              {label}
            </button>
          ))}
        </fieldset>
        {category && category.designs.length > 0 && (
          <label className="flex flex-wrap items-center gap-2 text-sm">
            Plantilla
            <select
              aria-label="Plantilla"
              value={design}
              onChange={(event) => setDesign(event.target.value)}
              className="max-w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2 py-1"
            >
              <option value="">Todas las plantillas</option>
              {category.designs.map((item) => (
                <option value={item.id} key={item.id}>
                  {item.id === "rough" ? "Rough" : item.name}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>}
      {scope && query.isSuccess && recipes.length > 0 && (
        <fieldset className="space-y-3">
          <legend className="text-sm font-semibold">Preferencias para videos nuevos</legend>
          <div className="flex flex-wrap items-end gap-3">
            {Array.from({ length: query.data.option_count ?? 2 }, (_, index) => (
              <label key={index} className="grid gap-1 text-xs">
                Preferencia {index + 1}
                <select
                  className="max-w-56 rounded-lg border border-zinc-700 bg-zinc-900 px-2 py-2 text-sm"
                  value={preferenceIds[index] ?? ""}
                  onChange={(event) => {
                    const next = [...preferenceIds];
                    const replacement = event.target.value;
                    const from = next.indexOf(replacement);
                    if (from >= 0 && from !== index) next[from] = next[index] ?? "";
                    next[index] = replacement;
                    setPreferenceDraft(next.filter(Boolean));
                  }}
                >
                  <option value="">Elegir automáticamente</option>
                  {recipes.map((recipe) => <option key={recipe.id} value={recipe.id}>{recipe.name}</option>)}
                </select>
              </label>
            ))}
            <button
              type="button"
              className="rounded-lg border border-zinc-600 px-3 py-2 text-sm disabled:opacity-50"
              disabled={!preferenceDraft || savePreferences.isPending}
              onClick={() => savePreferences.mutate(preferenceIds)}
            >
              {savePreferences.isPending ? "Guardando…" : "Guardar preferencias"}
            </button>
          </div>
          {savePreferences.isError && <p role="alert" className="text-sm">No se pudieron guardar las preferencias.</p>}
          {savePreferences.isSuccess && !preferenceDraft && <p role="status" className="text-sm">Preferencias guardadas.</p>}
        </fieldset>
      )}
      {query.isPending && <p role="status">Cargando miniaturas…</p>}
      {query.isError && (
        <p role="alert">
          No se pudo cargar la biblioteca.{" "}
          <button type="button" className="underline" onClick={() => void query.refetch()}>
            Reintentar
          </button>
        </p>
      )}
      {query.isSuccess && !visible.length && <p>No hay miniaturas para estos filtros.</p>}
      {(scope || category ? [own, shared] : [own]).map((group, index) => {
        const matchesGroup = group.filter(matches);
        if (!matchesGroup.length) return null;
        return (
          <div key={index === 0 ? "own" : "shared"} className="space-y-3">
            {(scope || category) && (
              <h3 className="text-sm font-semibold text-zinc-300">
                {index === 0 ? "Recetas propias" : scope ? "Bases compartidas" : "Compartidas disponibles"}
              </h3>
            )}
            {renderGrid("16:9", "grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3", matchesGroup)}
            {renderGrid("9:16", "grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4", matchesGroup)}
          </div>
        );
      })}

      {active && (
        <ThumbnailRecipeDialog
          card={active}
          family={variants}
          cards={recipes}
          visible={visible}
          categoryName={(id) => categories.find((category) => category.id === id)?.name ?? id}
          onSelect={setActive}
          onClose={() => setActive(null)}
          drafts={drafts.current}
        />
      )}
    </section>
  );
}
