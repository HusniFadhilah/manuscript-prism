/** Static export: FastAPI serves ./out. In `next dev`, run the API on :8000 and set NEXT_PUBLIC_API. */
export default { output: "export", trailingSlash: true, turbopack: { root: import.meta.dirname } };
