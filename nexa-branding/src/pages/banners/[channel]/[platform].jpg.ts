import type { APIRoute } from 'astro';
import { Banner } from '@/features/banners/components/Banner';
import { designs, formats } from '@/features/banners/lib/catalog';
import type { Platform } from '@/features/channels/model/types';

export function getStaticPaths() {
  return Object.keys(designs).flatMap((channel) =>
    Object.keys(formats).map((platform) => ({ params: { channel, platform } })),
  );
}
export const GET: APIRoute = async ({ params }) =>
  new Response(await Banner(params.channel!, params.platform as Platform), {
    headers: { 'Content-Type': 'image/jpeg' },
  });
