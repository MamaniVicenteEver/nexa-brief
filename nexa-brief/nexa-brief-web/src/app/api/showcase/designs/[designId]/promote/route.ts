import { forwardSessionApiRequest } from "@/infrastructure/api/session-api-proxy";

export const POST = (request: Request) => forwardSessionApiRequest(request, "showcase");
