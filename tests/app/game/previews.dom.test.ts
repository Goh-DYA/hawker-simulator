// @vitest-environment jsdom
/**
 * Tests of `PaintedPreview` in a DOM: a picture that cannot be loaded, such as a thumbnail that was
 * never cached for offline play, gives way to its fallback, and a new address is tried again.
 */
import { cleanup, fireEvent, render } from "@testing-library/react";
import { createElement } from "react";
import { afterEach, describe, expect, it } from "vitest";

import { PaintedPreview } from "@/app/game/previews";

afterEach(cleanup);

const show = (src: string) =>
  createElement(PaintedPreview, { src, fallback: createElement("i", null, "glyph") });

describe("PaintedPreview", () => {
  it("falls back to the glyph when its picture fails, until the picture changes", () => {
    const { container, rerender } = render(show("/art/thumb/stool.11111111.webp"));
    fireEvent.error(container.querySelector("img")!);
    expect(container.innerHTML).toBe("<i>glyph</i>");

    rerender(show("/art/thumb/stool.22222222.webp"));
    expect(container.querySelector("img")?.getAttribute("src")).toBe(
      "/art/thumb/stool.22222222.webp",
    );
  });
});
