'use strict';
// Only local stdin/stdout. No model requests or data-lake writes.
const fs = require('node:fs');
const engine = require('./mathjax617.bundle.js');
try {
  const input = fs.readFileSync(0, 'utf8');
  if (input.length > 300000) throw new Error('oversize');
  const batch = JSON.parse(input);
  if (!Array.isArray(batch) || batch.length > 24) throw new Error('batch');
  process.stdout.write(JSON.stringify(batch.map(item => engine.renderOne(item))));
} catch (_) {
  process.exitCode = 1;
}
