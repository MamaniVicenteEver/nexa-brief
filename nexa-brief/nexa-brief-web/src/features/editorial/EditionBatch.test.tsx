import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { expect, it, vi } from "vitest";
import { httpClient } from "@/infrastructure/api/http-client";
import messages from "../../../messages/es.json";
import { EditionBatch } from "./EditionBatch";

vi.mock("@/infrastructure/api/http-client", () => ({ httpClient: vi.fn() }));

it("envía un encargo persistente y recupera su estado al volver a abrir el modal", async () => {
  const request = vi.mocked(httpClient);
  let active: null | { id: string; state: string; editions: { locale: string; state: string }[] } =
    null;
  request.mockImplementation(async (path, options) => {
    if (path.includes("/capabilities"))
      return {
        operator: true,
        shared_executor: true,
        agents: [
          { provider: "codex", available: true, models: ["test"], reasoning_efforts: ["high"] },
        ],
      };
    if (options?.method === "POST")
      active = {
        id: "same-request",
        state: "running",
        editions: [{ locale: "en-US", state: "producing" }],
      };
    return active;
  });
  function open() {
    const client = new QueryClient();
    const mounted = render(
      <QueryClientProvider client={client}>
        <NextIntlClientProvider locale="es" messages={messages}>
          <EditionBatch
            videoId="qr"
            category="node_tech"
            locales={[{ locale: "en-US", name: "English" }]}
          />
        </NextIntlClientProvider>
      </QueryClientProvider>,
    );
    return () => {
      mounted.unmount();
      client.clear();
    };
  }
  const close = open();
  const provider = await screen.findByRole("combobox", { name: "Agente" });
  await waitFor(() => expect((provider as HTMLSelectElement).disabled).toBe(false));
  fireEvent.change(provider, { target: { value: "codex" } });
  fireEvent.click(screen.getByRole("button", { name: "Todas las ediciones compatibles" }));
  expect(await screen.findByText(/English · Preparando audio/)).toBeDefined();
  close();
  const closeReopened = open();
  expect(await screen.findByText(/English · Preparando audio/)).toBeDefined();
  expect(request.mock.calls.filter(([, options]) => options?.method === "POST")).toHaveLength(1);
  closeReopened();
});
