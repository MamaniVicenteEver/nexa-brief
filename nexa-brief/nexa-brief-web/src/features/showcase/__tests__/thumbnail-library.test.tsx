import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { ThumbnailLibrary } from "../components/ThumbnailLibrary";

const base = {
  id: "imperial-header",
  base_id: "imperial-header",
  number: 15,
  name: "Cabecera imperial",
  family: "Retrato",
  description: "Una cabecera y un retrato",
  use_if: "Usa un retrato",
  avoid_if: "",
  category_id: "node_atlas",
  design_id: null,
  format: "16:9",
  shared: true,
  size: [1280, 720],
  preview_url: "/api/v1/showcase/thumbnail-library/imperial-header/image",
};
const variation = {
  ...base,
  id: "face-of-the-company",
  number: 33,
  name: "El rostro de la empresa",
  category_id: "node_tech",
  design_id: "rough",
  shared: false,
};

vi.mock("@/infrastructure/api/http-client", () => ({
  resolveApiUrl: (path: string) => path,
  httpClient: async (path: string) =>
    path.endsWith("/thumbnail-library")
      ? {
          recipes: [base, variation],
          categories: [
            { id: "node_atlas", name: "NodeAtlas", designs: [{ id: "atlas", name: "Atlas" }] },
            { id: "node_tech", name: "NodeTech", designs: [{ id: "rough", name: "PROTOTIPO" }] },
            {
              id: "node_history",
              name: "NodeHistory",
              designs: [
                { id: "pelicula", name: "ARCHIVO 35" },
                { id: "carta", name: "CARTA" },
              ],
            },
          ],
        }
      : { ...base, guide: { images: {} }, inputs: { texts: {}, colors: {} } },
}));

afterEach(cleanup);

test("shows bases at home and filters category recipes by the real video designs", async () => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ThumbnailLibrary />
    </QueryClientProvider>,
  );
  await screen.findByRole("img", { name: "Cabecera imperial" });
  expect(screen.queryByRole("img", { name: "El rostro de la empresa" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: /Composiciones/ }));
  expect(screen.getByRole("img", { name: "El rostro de la empresa" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /NodeTech/ }));
  const rough = screen.getByRole("combobox", { name: "Plantilla" });
  expect(within(rough).getByRole("option", { name: "Rough" })).toBeTruthy();
  expect(screen.queryByRole("img", { name: "Cabecera imperial" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: /NodeHistory/ }));
  const history = screen.getByRole("combobox", { name: "Plantilla" });
  expect(within(history).getAllByRole("option")).toHaveLength(3);
  expect(screen.getByText("Compartidas disponibles")).toBeTruthy();
});
