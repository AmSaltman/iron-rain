// node bundle.js  ->  iron-rain.html : index.html with sim-core.js inlined, one file you can send to anyone.
// If iron-rain-deck.pptx (python3 deck.py) is present, the Slides view's download link carries it as a data: URL,
// so the single file still downloads the deck when it is shared alone.
const fs = require('fs'), path = require('path');
const here = (f) => path.join(__dirname, f);
const tag = '<script src="sim-core.js"></script>';
const deckLink = 'href="iron-rain-deck.pptx"';
const html = fs.readFileSync(here('index.html'), 'utf8');
if (!html.includes(tag)) throw new Error('index.html no longer contains ' + tag);
let out = html.replace(tag, () => '<script>\n' + fs.readFileSync(here('sim-core.js'), 'utf8') + '</script>');
// The Limits slide's illustrations are built from their name in limitFigures(): give each its data: URL instead.
const artHref = 'href="limits/${name}.jpg"';
if (!out.includes(artHref)) throw new Error('index.html no longer contains ' + artHref);
const art = {};
for (const f of fs.readdirSync(here('limits')).filter((f) => f.endsWith('.jpg'))) art[f.slice(0, -4)] = 'data:image/jpeg;base64,' + fs.readFileSync(here('limits/' + f)).toString('base64');
out = out.replace(artHref, () => `href="\${(${JSON.stringify(art)})[name]}"`);
let deckNote = 'deck not found, download link stays relative';
if (fs.existsSync(here('iron-rain-deck.pptx'))) {
  if (!out.includes(deckLink)) throw new Error('index.html no longer contains ' + deckLink);
  const b64 = fs.readFileSync(here('iron-rain-deck.pptx')).toString('base64');
  out = out.replace(deckLink, () => `href="data:application/vnd.openxmlformats-officedocument.presentationml.presentation;base64,${b64}"`);
  deckNote = `deck inlined, ${(b64.length / 1024).toFixed(0)} KB`;
}
fs.writeFileSync(here('iron-rain.html'), out);
console.log(`iron-rain.html  ${(out.length / 1024).toFixed(0)} KB  (${deckNote})`);
