// Tiny router for the static site: "/" serves index.html (html_handling "none" keeps /x.html URLs as-is,
// matching the canonical tags). Everything else goes to the static assets, unknown paths get 404.html.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/") {
      url.pathname = "/index.html";
      return env.ASSETS.fetch(new Request(url, request));
    }
    return env.ASSETS.fetch(request);
  },
};
