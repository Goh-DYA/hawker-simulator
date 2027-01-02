/**
 * Where the rendered art is served from. `tools/bake/pack.py` names the manifest after its content
 * and writes that name to `art.generated.json`, so a new build never reads an old cached manifest.
 */
import generated from "./art.generated.json";

/** Folder the rendered art is served from. */
export const ART_BASE_URL = "/art";
/** File name of the manifest inside {@link ART_BASE_URL}. */
export const ART_MANIFEST_NAME: string = generated.atlas;
