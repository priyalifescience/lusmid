// Caches the Pyodide packages the checker needs in node_modules/pyodide, so build_site.py can copy them.
// Run once in checker/ after `npm install`: node cache_pyodide.mjs (downloads from the Pyodide package index).
import { loadPyodide } from "pyodide";
const py = await loadPyodide();
await py.loadPackage(["jsonschema", "pyyaml", "micropip", "packaging", "pyarrow"]);
console.log("Pyodide packages cached in node_modules/pyodide");
