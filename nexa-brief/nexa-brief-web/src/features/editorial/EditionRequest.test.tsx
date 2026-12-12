import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { expect, it, vi } from "vitest";
import { httpClient } from "@/infrastructure/api/http-client";
import messages from "../../../messages/es.json";
import { EditionRequest } from "./EditionRequest";

vi.mock("@/infrastructure/api/http-client", () => ({ httpClient: vi.fn() }));

it("permite entregar un episodio a un proyecto externo con el ejecutor local indisponible", async () => {
  const request = vi.mocked(httpClient);
  request.mockImplementation(async (path) => {
    if (path.includes("/capabilities"))
      return { operator: true, agents: [], video_designs: [], image_designs: [] };
    if (path.includes("/editions/preflight"))
      return { ready: true, next_action: "create", issues: [] };
    if (path.includes("/editions/handoff"))
      return { code: "test-handoff", expires_at: "2026-12-10T19:00:00Z" };
    return null;
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <NextIntlClientProvider locale="es" messages={messages}>
        <EditionRequest category="node_tech" videoId="qr" locale="zh-CN" />
      </NextIntlClientProvider>
    </QueryClientProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Adaptar con MCP" }));
  expect(screen.queryByRole("button", { name: /^Preparar$/ })).toBeNull();
  fireEvent.click(await screen.findByRole("button", { name: "Encargar a un agente externo" }));
  expect(await screen.findByDisplayValue(/test-handoff/)).toBeDefined();
  expect(request).toHaveBeenCalledWith(expect.stringContaining("/editions/handoff"), {
    method: "POST",
    body: { video_id: "qr", locale: "zh-CN" },
  });
});
