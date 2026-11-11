// A flag that means "tell me what you do" must never do the thing (TASK-DK0352).
//
// `build.py --help` ran the default synthetic build and rewrote ignored output, costing a reviewer
// a rewrite. Help is answered before the program starts, and an argument the program does not know
// stops it before it writes anything.

export function askedForHelp(argv = process.argv.slice(2)) {
  return argv.includes('-h') || argv.includes('--help');
}

export function sayHelp(name, usage) {
  console.log(`usage: ${name} ${usage}`.trim());
  process.exit(0);
}

export function unknown(argv, known, name) {
  for (const one of argv) {
    if (one.startsWith('-') && !known.includes(one)) {
      console.error(`${name}: unknown argument '${one}'`);
      process.exit(2);
    }
  }
}
