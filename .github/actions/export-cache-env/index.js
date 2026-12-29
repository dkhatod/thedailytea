const fs = require("fs");

const names = [
  "ACTIONS_RUNTIME_TOKEN",
  "ACTIONS_CACHE_URL",
  "ACTIONS_RESULTS_URL",
  "ACTIONS_CACHE_SERVICE_V2",
  "ACTIONS_CACHE_MODE",
];
let exported = "";
for (const name of names) {
  const value = process.env[name];
  if (value) exported += `${name}=${value}\n`;
}
if (exported && process.env.GITHUB_ENV) {
  fs.appendFileSync(process.env.GITHUB_ENV, exported);
}
console.log(names.join(", "));
