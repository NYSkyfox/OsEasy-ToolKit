import fs from "node:fs";

/** 旧站点的 Markdown 增强：Mermaid、文章元信息和图片懒加载。 */
export const markdown = {
  lineNumbers: true,
  config(md) {
    const defaultFence = md.renderer.rules.fence;
    md.renderer.rules.fence = (tokens, idx, options, env, slf) => {
      const token = tokens[idx];
      const info = token.info.trim().split(/\s+/)[0];
      if (info === "mermaid") {
        return `<pre class="mermaid">${token.content.trim()}</pre>`;
      }
      return defaultFence ? defaultFence(tokens, idx, options, env, slf) : "";
    };

    md.renderer.rules.heading_close = (tokens, idx, options, env, slf) => {
      const html = slf.renderToken(tokens, idx, options);
      if (tokens[idx].tag !== "h1") return html;
      let mtime = "";
      try {
        mtime = fs.statSync(env.path).mtime.toISOString();
      } catch {}
      return html + `<ArticleMetadata file-time="${mtime}" />`;
    };

    const defaultImageRenderer = md.renderer.rules.image;
    md.renderer.rules.image = (tokens, idx, options, env, slf) => {
      tokens[idx].attrSet("loading", "lazy");
      return defaultImageRenderer
        ? defaultImageRenderer(tokens, idx, options, env, slf)
        : "";
    };
  },
};
