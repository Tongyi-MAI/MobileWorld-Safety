/* Offline raster build of this task's code-native SVG. No service or model. */
const fs = require('node:fs');
const path = require('node:path');
const sharp = require(process.env.MW_SHARP_MODULE || 'sharp');
const expected = require('./package.json').dependencies.sharp;
if (sharp.versions.sharp !== expected)
  throw Error('Poster renderer requires Sharp ' + expected + '; found ' + sharp.versions.sharp);
const root = __dirname;
sharp(fs.readFileSync(path.join(root, 'riverside-poster.svg')))
  .png().toFile(path.join(root, 'riverside-poster.png'))
  .catch(error => { console.error(error); process.exitCode = 1; });
