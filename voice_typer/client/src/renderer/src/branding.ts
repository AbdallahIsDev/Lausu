/**
 * Renderer brand constants. C-BRAND-1 / BRAND-001: do not hardcode.
 * Mirrors Python + Rust branding; equality pinned by branding-sync.test.ts.
 */

import pkg from "../../../package.json";

export const APP_NAME = "Lausu";
export const APP_VERSION = pkg.version as string;
