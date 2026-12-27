// Minimal Python syntax tokenizer for the landing page's static code (keeps Monaco off the landing page).
// Returns [{ t: type, v: text }] per line; types: kw, bi, str, num, com, def, plain.

const KW = new Set(["False", "None", "True", "and", "as", "assert", "async", "await", "break", "class", "continue", "def", "del",
  "elif", "else", "except", "finally", "for", "from", "global", "if", "import", "in", "is", "lambda", "nonlocal", "not", "or",
  "pass", "raise", "return", "try", "while", "with", "yield"]);
const BI = new Set(["len", "range", "print", "sum", "min", "max", "open", "list", "dict", "set", "str", "int", "float", "sorted", "enumerate", "zip"]);

const RE = /(#.*$)|([rRbBfFuU]{0,2}"(?:[^"\\]|\\.)*"|[rRbBfFuU]{0,2}'(?:[^'\\]|\\.)*')|(\b\d+(?:\.\d+)?\b)|([A-Za-z_]\w*)|(\s+)|(.)/g;

export function tokenizeLine(line) {
  const out = [];
  let afterDef = false;
  for (const m of line.matchAll(RE)) {
    const [v, com, str, num, word] = m;
    let t = "plain";
    if (com) t = "com";
    else if (str) t = "str";
    else if (num) t = "num";
    else if (word) {
      if (afterDef) { t = "def"; afterDef = false; }
      else if (KW.has(word)) { t = "kw"; afterDef = word === "def" || word === "class"; }
      else if (BI.has(word)) t = "bi";
    }
    const last = out[out.length - 1];
    if (last && last.t === t && t === "plain") last.v += v; else out.push({ t, v });
  }
  return out;
}
