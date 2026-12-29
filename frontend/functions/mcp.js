// Cloudflare Pages Function: /mcp → the HomeData operator on Horizon.
import { makeMcpProxy } from "@tollbooth-dpyc/web/pages-proxy";

export const onRequest = makeMcpProxy("https://homedata-mcp.fastmcp.app/mcp");
