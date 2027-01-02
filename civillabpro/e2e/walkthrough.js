// End-to-end walkthrough in a real browser: register, create a project and edit its settings, design a beam (check its deflection and
// crack width by calculation, revise it and compare the revisions with the screen and with each other, print it from the browser), a column, a circular column with a helix, a slab (its deflection calculated), a floor of slab panels (its deflection calculated),
// isolated footings (flat, sloped and stepped), combined, trapezoidal and strap footings (the strap footing for two members), a pile cap, a pile cap for columns in a line, a continuous beam (by coefficients and by elastic analysis, its deflection calculated), save, forecast a town's population
// (water engineering) and save it, work out the water demand from it and save that, then the transmission main, the service reservoir and the intake well from that, design a distribution network (write it as an EPANET file, read a zone from one and widen its pipes),
// select the pumps for the main (its figures taken into the form), design the treatment plant for the demand, simulate the network through
// the day (its pump started and stopped by the reservoir's level; write it as an EPANET file and read a zone into it), design the sewer
// network (sewerage engineering, its supply per head and years taken from the water demand), its manhole schedule and its pumping
// station (the network taken into each), design a rectangular water tank
// with the service reservoir's plan and levels
// and a circular one (the rectangular reservoir refused as its plan), import a schedule of rates,
// write a rate analysis, reprice it and see an estimate priced from it offered the new rate, write an estimate (measured and design quantities), invite a reviewer (no mail server: the owner hands over
// the link, the reviewer sets a password from it) who issues it, measure work and have it checked,
// prepare a running account bill and have the reviewer pass it, revise and compare the estimate, load the standards library and open a
// clause from a calculation (with an entry, a note and a bookmark), restrict the project to its members and open it again,
// keep files with a project, register documents and issue a transmittal, export and import a project (its files and register with it), back up the database (the files in it), download each report / schedule / drawing, switch theme, search, use the calculator,
// turn on two-factor sign-in and sign in with a code and with a recovery code, ask everyone to sign in with two factors (the reviewer sets
// them up as they sign in) and lift the rule, turn it off, set up single sign-on with a provider (a fake one here, in Node) and sign a new
// engineer in through it, reload.
//
//   1. start the API, on a fresh database (the backup step needs one organisation alone), and the web client (see README.md)
//   2. node e2e/walkthrough.js <folder for screenshots> [base URL, default http://127.0.0.1:5173]
//
// Needs the `playwright` package (`npm ci` in e2e/ installs the version CI uses) and a Chromium it can launch. Exits
// non-zero on any failure and prints every browser console error it saw; on a failure it also saves each open page as
// FAILED-<n>.png. CI runs it against the built client served by the API (UI-014, the walkthrough job).
const { chromium } = require('playwright');
const crypto = require('crypto');
const http = require('http');

/** A stand-in OpenID Connect provider for the single sign-on step (IDN-013), on this machine: discovery, a sign-in page, the token
 *  endpoint (checking the client's secret, the redirect URI and the PKCE verifier) and the keys. It signs ID tokens with Node's own
 *  RSA, so the server's verifier (written with Python's standard library) is checked against an independent implementation. */
async function fakeProvider() {
  const { publicKey, privateKey } = crypto.generateKeyPairSync('rsa', { modulusLength: 2048 });
  const jwk = { ...publicKey.export({ format: 'jwk' }), kid: 'walkthrough-1', use: 'sig', alg: 'RS256' };
  const secret = crypto.randomBytes(18).toString('base64url');
  const grants = new Map();
  const b64 = (x) => Buffer.from(typeof x === 'string' ? x : JSON.stringify(x)).toString('base64url');
  const send = (res, status, body, type = 'application/json') => { res.writeHead(status, { 'Content-Type': type }); res.end(type === 'application/json' ? JSON.stringify(body) : body); };
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  let issuer = '';
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, issuer);
    if (url.pathname === '/.well-known/openid-configuration') {
      return send(res, 200, { issuer, authorization_endpoint: `${issuer}/authorize`, token_endpoint: `${issuer}/token`, jwks_uri: `${issuer}/jwks`,
        response_types_supported: ['code'], id_token_signing_alg_values_supported: ['RS256'], code_challenge_methods_supported: ['S256'],
        token_endpoint_auth_methods_supported: ['client_secret_basic'] });
    }
    if (url.pathname === '/jwks') return send(res, 200, { keys: [jwk] });
    if (url.pathname === '/authorize') {
      const q = Object.fromEntries(url.searchParams);
      if (q.response_type !== 'code' || q.code_challenge_method !== 'S256' || !q.code_challenge || !q.nonce || !q.state) return send(res, 400, 'bad request', 'text/plain');
      const hidden = Object.entries(q).map(([k, v]) => `<input type="hidden" name="${esc(k)}" value="${esc(v)}">`).join('');
      return send(res, 200, `<!doctype html><title>Sahyadri directory</title><body style="font-family:sans-serif;max-width:360px;margin:80px auto">
        <h1>Sahyadri directory</h1><p>Signed in as ${esc(q.login_hint)}. Allow CivilLabPro to know your name and email?</p>
        <form action="/approve" method="get">${hidden}<button>Continue</button></form></body>`, 'text/html');
    }
    if (url.pathname === '/approve') {
      const q = Object.fromEntries(url.searchParams);
      const code = crypto.randomBytes(16).toString('base64url');
      grants.set(code, q);
      res.writeHead(302, { Location: `${q.redirect_uri}?${new URLSearchParams({ code, state: q.state })}` });
      return res.end();
    }
    if (url.pathname === '/token' && req.method === 'POST') {
      let body = '';
      req.on('data', (c) => { body += c; });
      req.on('end', () => {
        const f = Object.fromEntries(new URLSearchParams(body));
        const g = grants.get(f.code);
        grants.delete(f.code);
        const basic = 'Basic ' + Buffer.from(`${encodeURIComponent(f.client_id ?? '')}:${encodeURIComponent(secret)}`).toString('base64');
        if (!g || f.grant_type !== 'authorization_code' || f.redirect_uri !== g.redirect_uri || req.headers.authorization !== basic
          || f.client_id !== g.client_id || crypto.createHash('sha256').update(f.code_verifier ?? '').digest('base64url') !== g.code_challenge) {
          return send(res, 400, { error: 'invalid_grant' });
        }
        const now = Math.floor(Date.now() / 1000);
        const signingInput = `${b64({ alg: 'RS256', kid: jwk.kid, typ: 'JWT' })}.${b64({ iss: issuer, aud: g.client_id, sub: `wt-${g.login_hint}`,
          email: g.login_hint, email_verified: true, name: 'Meera Shah', nonce: g.nonce, iat: now, exp: now + 300 })}`;
        const signature = crypto.sign('sha256', Buffer.from(signingInput), privateKey).toString('base64url'); // RSASSA-PKCS1-v1_5
        send(res, 200, { access_token: crypto.randomBytes(16).toString('hex'), token_type: 'Bearer', expires_in: 300, id_token: `${signingInput}.${signature}` });
      });
      return undefined;
    }
    return send(res, 404, 'not found', 'text/plain');
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  issuer = `http://127.0.0.1:${server.address().port}`;
  return { issuer, secret, close: () => new Promise((resolve) => server.close(resolve)) };
}
const out = process.argv[2] || '.';
const BASE = process.argv[3] || process.env.BASE || 'http://127.0.0.1:5173';
const errors = [];
let browser = null;
// An illustrative zone of the town as an EPANET model holds it (WAT-040): made up for this walkthrough.
const ZONE_2 = [
  '[TITLE]',
  "Sahyadri Nagar zone 2, from the town's EPANET model",
  'An illustrative network made up for this walkthrough',
  '',
  '[JUNCTIONS]',
  ';ID   Elev   Demand  Pattern',
  ' J-1  584.0  1.8     DAY',
  ' J-2  582.5  2.4     DAY',
  ' J-3  581.0  2.1     DAY',
  ' J-4  583.0  1.6     DAY',
  ' J-5  579.5  2.8     DAY',
  ' J-6  580.0  2.2     DAY',
  ' J-7  578.5  1.9     DAY',
  ' J-8  577.0  2.6     DAY',
  ' J-9  576.5  1.4     DAY',
  '',
  '[RESERVOIRS]',
  ';ID   Head',
  ' ESR-1 614.0',
  '',
  '[TANKS]',
  ';ID   Elev   Init  Min  Max  Diam  MinVol',
  ' ESR-2 597.0 3.0   1.5  5.0  14    0',
  '',
  '[PIPES]',
  ';ID    Node1  Node2  Length  Diam  Rough  Minor  Status',
  ' P-1   ESR-1  J-1    900     250   130    0      Open',
  ' P-2   J-1    J-2    420     200   130    0      Open',
  ' P-3   J-2    J-3    380     150   130    0      Open',
  ' P-4   J-1    J-4    400     200   130    0      Open',
  ' P-5   J-2    J-5    410     150   130    0      Open',
  ' P-6   J-4    J-5    450     150   130    0      Open',
  ' P-7   J-3    J-6    360     150   130    0      Open',
  ' P-8   J-5    J-6    390     150   130    0      Open',
  ' P-9   J-5    J-8    430     150   130    0      Open',
  ' P-10  J-6    J-7    350     100   130    0      Open',
  ' P-11  J-7    J-8    370     100   130    0      Closed',
  ' P-12  J-8    J-9    300     100   130    0      Open',
  ' P-13  ESR-2  J-7    650     200   130    0.5    Open',
  '',
  '[PATTERNS]',
  ';ID   Multipliers',
  ' DAY  0.6 0.5 0.5 0.6 0.9 1.6 2.2 2.0 1.6 1.2 1.0 0.9',
  ' DAY  0.9 0.8 0.8 0.9 1.1 1.5 1.9 1.8 1.3 1.0 0.8 0.7',
  '',
  '[TIMES]',
  ' Duration           24:00',
  ' Hydraulic Timestep 1:00',
  ' Pattern Timestep   1:00',
  '',
  '[OPTIONS]',
  ' Units      LPS',
  ' Headloss   H-W',
  ' Pattern    DAY',
  '',
  '[COORDINATES]',
  ';Node  X       Y',
  ' ESR-1  0      1000',
  ' ESR-2  1500   -300',
  ' J-1    700    900',
  ' J-2    1100   900',
  ' J-3    1450   900',
  ' J-4    700    500',
  ' J-5    1100   500',
  ' J-6    1450   500',
  ' J-7    1450   100',
  ' J-8    1100   100',
  ' J-9    1100   -200',
  '',
  '[END]',
].join('\n') + '\n';

(async () => {
  browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: Number(process.env.DSF || 1), acceptDownloads: true, colorScheme: 'light' });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  // A screen that failed and was caught by an error boundary reports itself to the server: that is a failure here too.
  const clientErrors = (who) => (r) => { if (r.url().includes('/api/v1/client-errors')) errors.push(`${who}client error reported: ${r.postData()}`); };
  ctx.on('request', clientErrors(''));
  const shot = (n) => page.screenshot({ path: `${out}/${n}.png` });
  const step = (s) => console.log('STEP', s);

  await page.goto(BASE + '/');
  await page.waitForURL('**/login');
  await shot('01-login');
  step('forgotten password, with no mail server');
  await page.getByRole('link', { name: 'Forgot your password?' }).click();
  await page.getByText(/This server does not send email/).waitFor();
  await shot('01b-forgotten-password');
  await page.getByRole('link', { name: 'Back to sign in' }).click();
  await page.waitForURL('**/login');
  step('register');
  await page.getByRole('button', { name: /Create an organisation/ }).click();
  await page.getByLabel('Organisation', { exact: true }).fill('Sahyadri Consultants');
  await page.getByLabel('Your name').fill('Asha Kulkarni');
  const ownerEmail = `asha${Date.now()}@sahyadri.example`;
  await page.getByLabel('Email').fill(ownerEmail);
  await page.getByLabel('Password').fill('Structure2026');
  const [registered] = await Promise.all([page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/register')),
    page.getByRole('button', { name: 'Create organisation' }).click()]);
  if (!/^[0-9a-f]{32}$/.test(registered.headers()['x-request-id'] ?? '')) throw new Error(`no request id on the API's answer: ${JSON.stringify(registered.headers())}`);
  await page.getByRole('heading', { name: /Welcome, Asha/ }).waitFor();
  await shot('02-dashboard-empty');

  step('organisation letterhead: address, contact and a logo for every report');
  await page.getByRole('link', { name: 'Organisation', exact: true }).click();
  await page.getByRole('heading', { name: 'Organisation' }).waitFor();
  await page.getByLabel('Address', { exact: true }).fill('4th floor, Shanti Arcade\nNear Kalawad Road\nRajkot 360005, Gujarat');
  await page.getByLabel('Contact', { exact: true }).fill('+91 281 255 0000, office@sahyadri.example');
  await page.getByRole('button', { name: 'Save changes' }).click();
  await page.getByText('Organisation saved').waitFor();
  // a made-up logo, drawn by the browser: a mark and a word on a transparent ground, twice as wide as tall
  const logo = Buffer.from((await page.evaluate(() => {
    const c = Object.assign(document.createElement('canvas'), { width: 480, height: 240 });
    const g = c.getContext('2d');
    g.fillStyle = '#1f5fbf'; g.beginPath(); g.moveTo(20, 200); g.lineTo(110, 40); g.lineTo(200, 200); g.fill();
    g.fillStyle = '#eb6834'; g.fillRect(80, 130, 60, 70);
    g.fillStyle = '#1b2430'; g.font = 'bold 72px sans-serif'; g.textBaseline = 'middle'; g.fillText('SC', 230, 125);
    return c.toDataURL('image/png');
  })).split(',')[1], 'base64');
  await page.getByLabel('Logo file').setInputFiles({ name: 'sahyadri-logo.png', mimeType: 'image/png', buffer: logo });
  await page.getByText('Logo saved').waitFor();
  await page.getByRole('table', { name: 'Title block' }).getByRole('img', { name: 'Logo of Sahyadri Consultants' }).waitFor();
  await page.getByLabel('Address and contact').getByText(/Near Kalawad Road, Rajkot 360005/).waitFor();
  await page.waitForTimeout(300);
  await shot('02b-organisation');

  step('project');
  await page.getByRole('toolbar').getByRole('button', { name: 'New project' }).click();
  await page.getByLabel('Job number').fill(`SC-${Date.now() % 100000}`);
  await page.getByLabel('Project name').fill('Ward 12 Community Hall');
  await page.getByLabel('Client').fill('Municipal Corporation');
  await page.getByLabel('Location').fill('Rajkot');
  await shot('03-new-project');
  await page.getByRole('button', { name: 'Create project' }).click();
  await page.getByRole('heading', { name: /Ward 12 Community Hall/ }).waitFor();
  const projectUrl = page.url();

  step('project settings');
  await page.getByRole('link', { name: 'Project settings' }).click();
  await page.getByRole('heading', { name: 'Project settings' }).waitFor();
  await page.getByLabel('Client').fill('Rajkot Municipal Corporation');
  await page.getByLabel('Start date').fill('2026-04-01');
  await page.getByLabel('Description').fill('Two-storey community hall with a 600-seat auditorium');
  await page.waitForTimeout(300); // the labels settle
  await shot('03b-project-settings');
  await page.getByRole('button', { name: 'Save changes' }).click();
  await page.getByText('Rajkot Municipal Corporation, Rajkot').waitFor();
  await page.getByText(/600-seat auditorium/).waitFor();

  step('project files: a soil report and a drawing kept with the project, one renamed and described, one downloaded');
  const soil = Buffer.from('%PDF-1.7\n% Soil investigation report, bore holes BH1 to BH4, SBC 200 kN/m2\n'.repeat(400));
  await page.getByLabel('Files to add').setInputFiles([
    { name: 'soil-report.pdf', mimeType: 'application/pdf', buffer: soil },
    { name: 'GA drawing Rev B.dwg', mimeType: 'application/octet-stream', buffer: Buffer.from('AC1032 general arrangement') },
  ]);
  await page.getByText('2 files added').waitFor({ timeout: 15000 });
  await page.getByRole('button', { name: 'Edit soil-report.pdf' }).click();
  await page.getByRole('dialog').getByLabel('Name').fill('Soil investigation report.pdf');
  await page.getByRole('dialog').getByLabel('Description').fill('Geotechnical consultant, March 2026: bore holes BH1 to BH4, SBC 200 kN/m2 at 1.5 m');
  await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click();
  await page.getByRole('button', { name: 'Download Soil investigation report.pdf' }).waitFor();
  await page.getByText('2 files, 29 KB. Up to 25 MB a file.').waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.getByRole('button', { name: 'Download Soil investigation report.pdf' }).click()]);
    await dl.saveAs(`${out}/export-project-file.pdf`);
    if (dl.suggestedFilename() !== 'Soil investigation report.pdf') throw new Error('the file downloads as ' + dl.suggestedFilename());
    if (!require('fs').readFileSync(`${out}/export-project-file.pdf`).equals(soil)) throw new Error('the downloaded file differs from the one added');
  }
  await page.getByRole('alert').filter({ hasText: 'File updated' }).waitFor({ state: 'hidden', timeout: 10000 });
  await page.getByRole('heading', { name: 'Files' }).scrollIntoViewIfNeeded();
  await page.waitForTimeout(500); // the last notice has faded
  await shot('03c-project-files');

  step('workspace');
  await page.getByRole('link', { name: /New RCC beam/ }).click();
  await page.getByText('All checks', { exact: false }).first().waitFor({ timeout: 15000 }).catch(() => {});
  await page.getByText('3-T16').first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('04-workspace');

  step('edit');
  const depth = page.locator('#pg-depth_mm');
  await depth.fill('500');
  await page.getByText('4-T12').first().waitFor({ timeout: 10000 });
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  await page.waitForTimeout(500);
  await shot('05-saved');

  step('exports');
  for (const [id, ext] of [['pdf', '.pdf'], ['docx', '.docx'], ['xlsx', '.xlsx'], ['dxf', '.dxf']]) {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator(`[data-ribbon="${id}"]`).click()]);
    const p = `${out}/export${ext}`;
    await dl.saveAs(p);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(p).size);
  }
  // The Word report is a Word document: a zip holding the document part, its header (the title block) and pictures.
  const word = require('fs').readFileSync(`${out}/export.docx`).toString('latin1');
  if (!word.startsWith('PK') || !['word/document.xml', 'word/header1.xml', 'word/media/'].every((part) => word.includes(part))) throw new Error('the Word report is not a Word document');
  // the PDF's title block carries the logo: one picture in the file, however many pages (the drawings are lines)
  if (!require('fs').readFileSync(`${out}/export.pdf`).toString('latin1').includes('/Subtype /Image')) throw new Error('the report has no logo');

  step('panels');
  await page.getByText('Checks', { exact: true }).first().click();
  await page.waitForTimeout(300);
  await shot('06-checks');
  await page.getByText('Bar schedule', { exact: true }).first().click();
  await page.waitForTimeout(300);
  await page.getByText('Longitudinal section', { exact: true }).first().click();
  await page.waitForTimeout(400);
  await shot('07-bbs-elevation');

  step('invalid input');
  await page.locator('#pg-width_mm').fill('50');
  await page.getByText('Not less than 150.').waitFor();
  await page.waitForTimeout(500); // longer than the input debounce: correcting the value must not send the stale one
  await shot('08-invalid');
  await page.locator('#pg-width_mm').fill('230');

  step('deflection and crack width by calculation, then back to the span/depth rule (STR-018)');
  await page.getByLabel('Deflection check').selectOption('calculated');
  await page.getByLabel('Sustained part of the imposed load').waitFor();
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByText(/Crack width \(Annex F\)/).first().waitFor({ timeout: 10000 });
  await page.getByText(/Deflection by calculation \(Annex C\)/).first().scrollIntoViewIfNeeded();
  await page.waitForTimeout(400);
  await shot('07c-deflection-calculated');
  await page.getByLabel('Deflection check').selectOption('span_depth');
  await page.getByText(/Deflection control \(span to effective depth\)/).first().waitFor({ timeout: 10000 });

  step('design revision history');
  await page.locator('#pg-depth_mm').fill('550');
  await page.waitForTimeout(500);
  await page.keyboard.press('Control+s');
  await page.getByText('Saved as revision R1').first().waitFor({ timeout: 10000 });
  await page.getByText('Revisions', { exact: true }).first().click();
  const r0 = page.getByRole('region', { name: 'Revision R0' });
  await r0.getByRole('table', { name: 'Inputs changed' }).getByText('550').waitFor({ timeout: 10000 });
  await page.waitForTimeout(300);
  await shot('08b-revisions');
  for (const [name, ext] of [['Report of R0', 'pdf'], ['Word report of R0', 'docx']]) {
    const button = r0.getByRole('button', { name, exact: true });
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), button.click()]);
    if (!dl.suggestedFilename().endsWith(`_R0_report.${ext}`)) throw new Error(`${name} saved as ${dl.suggestedFilename()}`);
    const p = `${out}/export-R0.${ext}`;
    await dl.saveAs(p);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(p).size);
  }
  // STR-027: R0 against R1 as the server worked them out, and the comparison as a PDF
  await page.getByLabel('Compare with').selectOption('1');
  const pair = page.getByRole('group', { name: 'R0 compared with R1' });
  await pair.getByRole('table', { name: 'Inputs compared' }).getByText('550').waitFor({ timeout: 10000 });
  await pair.getByRole('table', { name: 'Steel by diameter' }).waitFor();
  await page.mouse.move(1, 1); // the Word button's tooltip, from the download above, off the shot
  await page.waitForTimeout(300);
  await shot('08c-revisions-compared');
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), pair.getByRole('button', { name: 'Comparison of R0 and R1' }).click()]);
    if (!dl.suggestedFilename().endsWith('_R0_R1_comparison.pdf')) throw new Error(`the comparison saved as ${dl.suggestedFilename()}`);
    await dl.saveAs(`${out}/revisions-compared.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/revisions-compared.pdf`).size);
  }
  await page.getByLabel('Compare with').selectOption('');
  await r0.getByRole('table', { name: 'Inputs changed' }).waitFor();
  await r0.getByRole('button', { name: 'Load these inputs' }).click();
  await page.getByText('unsaved changes').waitFor();
  await r0.getByText('The same inputs as on screen.').waitFor();
  await page.locator('[data-ribbon="revert"]').click();
  await r0.getByRole('table', { name: 'Inputs changed' }).waitFor();
  await page.getByText('Properties', { exact: true }).first().click();

  step('print the saved revision from the browser');
  if (!(await page.locator('[data-ribbon="print"]').isEnabled())) throw new Error('Print is not enabled');
  await page.emulateMedia({ media: 'print' });
  await page.evaluate(() => window.dispatchEvent(new Event('beforeprint'))); // what Ctrl P or the ribbon's Print fires
  await page.getByRole('table', { name: 'Title block' }).getByText('R1 (draft)').waitFor();
  await page.getByRole('table', { name: 'Title block' }).getByRole('img', { name: 'Logo of Sahyadri Consultants' }).waitFor();
  await page.pdf({ path: `${out}/print-B1.pdf`, format: 'A4' });
  console.log('print', 'print-B1.pdf', require('fs').statSync(`${out}/print-B1.pdf`).size);
  await page.evaluate(() => window.dispatchEvent(new Event('afterprint')));
  await page.emulateMedia({ media: 'screen' });
  if (await page.locator('.clp-print').count()) throw new Error('the print version stayed in the page');

  step('dark + palette');
  await page.keyboard.press('Alt+t');
  await page.waitForTimeout(400);
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByText('Section A-A', { exact: true }).first().click();
  await page.waitForTimeout(300);
  await shot('09-dark-workspace');
  await page.keyboard.press('Control+k');
  await page.getByPlaceholder(/or type a command/).fill('B1');
  await page.getByRole('option', { name: /beam B1/i }).waitFor({ timeout: 8000 });
  await shot('10-palette');
  await page.keyboard.press('Escape');
  await page.keyboard.press('Alt+c');
  await page.getByLabel('Expression').fill('0.87*500*bar(16,3)/1000');
  await page.keyboard.press('Enter');
  await page.waitForTimeout(300);
  await shot('11-calculator');
  await page.keyboard.press('Alt+c');

  step('column');
  await page.locator('[data-ribbon="project"]').click();
  await page.getByRole('link', { name: /New RCC column/ }).click();
  await page.getByText('12-T12').first().waitFor({ timeout: 15000 });
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Interaction about the x axis/ }).waitFor({ timeout: 10000 });
  await page.waitForTimeout(600);
  await shot('c1-column-charts-dark');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  for (const [id, ext] of [['pdf', '.pdf'], ['xlsx', '.xlsx'], ['dxf', '.dxf']]) {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator(`[data-ribbon="${id}"]`).click()]);
    await dl.saveAs(`${out}/export-column${ext}`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-column${ext}`).size);
  }
  await page.getByText('Section', { exact: true }).first().click();
  await page.getByText('Checks', { exact: true }).first().click();
  await page.keyboard.press('Alt+t');
  await page.waitForTimeout(500);
  await shot('c2-column-light');
  await page.getByText('Charts', { exact: true }).first().click();
  await page.waitForTimeout(500);
  await shot('c3-column-charts-light');
  await page.keyboard.press('Alt+t');
  await page.waitForTimeout(300);

  // Slab, footings and continuous beam: the drawing tabs follow the element's views.
  for (const el of [
    { name: 'circular-column', link: /New RCC circular column/, key: '14-T16', first: 'Section', second: 'Elevation of one lift' },
    { name: 'slab', link: /^New RCC slab$/, key: 'Two-way, Table 26 case 4', first: 'Plan', second: 'Section across the short span' },
    { name: 'slab-panels', link: /New RCC slab panels/, key: '6 (3 x 2)', first: 'Plan', second: 'Section along x, through the first row' },
    { name: 'footing', link: /New RCC isolated footing/, key: '2200 x 2050 x 450', first: 'Plan', second: 'Section along L' },
    { name: 'combined-footing', link: /New RCC combined footing/, key: '6100 x 1950 x 900', first: 'Plan', second: 'Section along the footing' },
    { name: 'trapezoidal-footing', link: /New RCC trapezoidal footing/, key: '4925 x 3300/1500 x 1050', first: 'Plan',
      second: 'Section along the footing' },
    { name: 'strap-footing', link: /New RCC strap footing/, key: '1600 x 3200 x 700', first: 'Plan', second: 'Section along the strap' },
    { name: 'pile-cap', link: /^New RCC pile cap$/, key: '4 (2 x 2) at 1500', first: 'Plan', second: 'Section along L' },
    { name: 'combined-pile-cap', link: /New RCC pile cap for columns in a line/, key: '8 (4 x 2) at 1500', first: 'Plan',
      second: 'Section along L, on the line of the columns' },
    { name: 'retaining-wall', link: /New RCC retaining wall/, key: '3500 x 350', first: 'Section through the wall',
      second: 'Elevation of the earth face' },
    { name: 'staircase', link: /New RCC staircase/, key: 'T12 @ 120', first: 'Section along the flight', second: 'Section across the waist' },
    { name: 'dog-legged-stair', link: /New RCC dog-legged stair/, key: '20 x 150', first: 'Plan of the stair', second: 'Section across the landing' },
    { name: 'open-well-stair', link: /New RCC quarter-turn or open-well stair/, key: 'T8 @ 100, T8 @ 130, T8 @ 100', first: 'Plan of the stair',
      second: 'Section along flight 2, between the landings' },
    { name: 'stair-across', link: /New RCC stair spanning across/, key: '3-T8 a step', first: 'Section along the flight',
      second: 'Section across a step at mid-tread' },
    { name: 'continuous', link: /New RCC continuous beam/, key: '10-T12 (6+4)', first: 'Span 1: support 1 to support 2',
      second: 'Sections A-A and B-B' },
  ]) {
    step(el.name);
    await page.locator('[data-ribbon="project"]').click();
    await page.getByRole('link', { name: el.link }).click();
    await page.getByText(el.key).first().waitFor({ timeout: 15000 });
    await page.getByText(el.first, { exact: true }).first().waitFor({ timeout: 10000 });
    await page.waitForTimeout(500);
    await shot(`${el.name}-1-plan`);
    if (el.name === 'footing') { // founded 1500 below the ground: the take-off adds the excavation and backfill (EST-007)
      await page.getByLabel('Founding depth', { exact: true }).fill('1500');
      await page.getByText('Quantities', { exact: true }).first().click();
      await page.getByText('Excavation', { exact: true }).first().waitFor({ timeout: 10000 });
      await page.getByText(/^9\.253 m3$/).first().waitFor({ timeout: 10000 }); // 2.5 x 2.35 x 1.575
      await shot('footing-1b-earthwork');
      // a working space of 300 and sides at 1 in 2 (EST-011): the pit 3100 x 2950 at its bottom, 1575 deep, by the prismoid 23.210 m3
      await page.getByLabel('Working space', { exact: true }).fill('300');
      await page.getByLabel('Side slope', { exact: true }).fill('0.5');
      await page.getByText(/^23\.210? m3$/).first().waitFor({ timeout: 10000 });
      await page.getByText(/^20\.598 m3$/).first().waitFor({ timeout: 10000 }); // the backfill gains all the pit gains
      await shot('footing-1c-working-space');
      await page.getByLabel('Working space', { exact: true }).fill('0');
      await page.getByLabel('Side slope', { exact: true }).fill('0');
      await page.getByText(/^9\.253 m3$/).first().waitFor({ timeout: 10000 });
    }
    if (el.name === 'slab') { // the deflection of a metre strip across the short span calculated, and the crack widths (STR-069), then back to the rule
      await page.getByLabel('Deflection check').selectOption('calculated');
      await page.getByLabel('Sustained part of the imposed load').waitFor();
      await page.getByText('Calculation', { exact: true }).first().click();
      await page.getByText('7. Deflection and crack width by calculation (Annex C, Annex F)').first().waitFor({ timeout: 10000 });
      await page.getByText(/^Two-way panel: the short span's middle strip/).first().scrollIntoViewIfNeeded();
      await page.waitForTimeout(400);
      await shot('slab-1b-deflection-calculated');
      await page.getByLabel('Deflection check').selectOption('span_depth');
      await page.getByText(/^7\. Deflection$/).first().waitFor({ timeout: 10000 });
    }
    if (el.name === 'slab-panels') { // a floor of six panels (STR-033): the support moments made equal (Cl. 24.4.1), or the larger taken
      await page.getByRole('table', { name: 'Bays along x', exact: true }).waitFor();
      await page.getByText(/^10\.86\s/).first().waitFor({ timeout: 10000 }); // P1-P2: 11.32 and 10.34 distributed
      await page.getByLabel('Unequal support moments of adjacent panels').selectOption('larger');
      await page.getByText(/^11\.32\s/).first().waitFor({ timeout: 10000 });
      await page.getByLabel('Unequal support moments of adjacent panels').selectOption('distributed');
      await page.getByText(/^10\.86\s/).first().waitFor({ timeout: 10000 });
      // each panel's middle strip on its moments after Cl. 24.4.1 at service load, and the crack widths (STR-070), then back to the rule
      await page.getByLabel('Deflection check').selectOption('calculated');
      await page.getByLabel('Sustained part of the imposed load').waitFor();
      await page.getByText('Calculation', { exact: true }).first().click();
      await page.getByText('8. Deflection and crack width by calculation (Annex C, Annex F)').first().waitFor({ timeout: 10000 });
      await page.getByText(/^P2: the short span's middle strip/).first().scrollIntoViewIfNeeded();
      await page.waitForTimeout(400);
      await shot('slab-panels-1b-deflection-calculated');
      await page.getByLabel('Deflection check').selectOption('span_depth');
      await page.getByText(/^8\. Deflection$/).first().waitFor({ timeout: 10000 });
    }
    if (el.name === 'pile-cap') { // the fewest piles that carry the load (STR-021): two for a lighter column, three, four again for the default
      await page.getByLabel('Service axial load').fill('1200');
      await page.getByText('2 (2 x 1) at 1500').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Service axial load').fill('2000'); // three in a triangle (STR-050), its corners cut, bands over the piles
      await page.getByText('3 (triangle) at 1500').first().waitFor({ timeout: 10000 });
      await page.getByText('6-T20 @ 120 in each of three').first().waitFor({ timeout: 10000 });
      await shot('pile-cap-1b-triangle');
      await page.getByLabel('Service axial load').fill('3000');
      await page.getByText(el.key).first().waitFor({ timeout: 10000 });
    }
    if (el.name === 'retaining-wall') { // a backfill sloping at 15 degrees (STR-023): a wider, thicker base, then level again
      await page.getByLabel('Slope of the backfill beta').fill('15');
      await page.getByText('4300 x 450').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Slope of the backfill beta').fill('0');
      await page.getByText(el.key).first().waitFor({ timeout: 10000 });
      await page.getByLabel('Water behind the wall').selectOption('water_table'); // water up to the top (STR-054), then 2 m down
      await page.getByText('9200 x 450').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Depth of the water table h_w').fill('2000');
      await page.getByText('5850 x 450').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Depth of the water table h_w').fill('4500');
      await page.getByText('3850 x 350').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Earthquake', { exact: true }).selectOption('seismic'); // the earthquake with the water 4.5 m down (STR-063), then none
      await page.getByText('7450 x 500').first().waitFor({ timeout: 20000 });
      await page.getByLabel('Earthquake', { exact: true }).selectOption('none');
      await page.getByText('3850 x 350').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Water behind the wall').selectOption('drained');
      await page.getByText(el.key).first().waitFor({ timeout: 10000 });
      await page.getByLabel('Earthquake', { exact: true }).selectOption('seismic'); // Mononobe and Okabe's pressure and the inertia (STR-061), then none
      await page.getByText('6000 x 500').first().waitFor({ timeout: 10000 });
      await page.getByText('6. Earthquake').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Earthquake', { exact: true }).selectOption('none');
      await page.getByText(el.key).first().waitFor({ timeout: 10000 });
      await page.getByLabel('Layers of the soil').selectOption('two'); // two level layers (STR-062), then a cohesive soil, then one cohesionless again
      await page.getByText('3100 x 300').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Slope of the backfill beta').fill('10'); // the layers parallel to a slope (STR-064), then level in the earthquake
      await page.getByText('3350 x 350').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Slope of the backfill beta').fill('0');
      await page.getByText('3100 x 300').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Earthquake', { exact: true }).selectOption('seismic');
      await page.getByText('5250 x 450').first().waitFor({ timeout: 20000 });
      await page.getByLabel('Earthquake', { exact: true }).selectOption('none');
      await page.getByText('3100 x 300').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Layers of the soil').selectOption('one');
      await page.getByText(el.key).first().waitFor({ timeout: 10000 });
      await page.getByLabel("Effective cohesion c'").fill('5');
      await page.getByText('2600 x 350').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Slope of the backfill beta').fill('10'); // a cohesive soil under a slope (STR-064), then level again
      await page.getByText('2800 x 400').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Slope of the backfill beta').fill('0');
      await page.getByText('2600 x 350').first().waitFor({ timeout: 10000 });
      await page.getByLabel("Effective cohesion c'").fill('0');
      await page.getByText(el.key).first().waitFor({ timeout: 10000 });
      await page.getByLabel('Coefficient of friction mu').fill('0.7'); // a high-friction tall wall: a thinner, wider base (STR-060), then back
      await page.getByLabel('Retained height h_r').fill('6000');
      await page.getByText('4250 x 550').first().waitFor({ timeout: 15000 });
      await page.getByLabel('Coefficient of friction mu').fill('0.5');
      await page.getByLabel('Retained height h_r').fill('4000');
      await page.getByText(el.key).first().waitFor({ timeout: 15000 });
      await page.getByLabel('Type of wall').selectOption('counterfort'); // counterforts (STR-052): 4 m, then 6 m, then the cantilever again
      await page.getByText('4 x 300 at 2620, 4-T25').first().waitFor({ timeout: 15000 });
      await page.getByLabel('Retained height h_r').fill('6000');
      await page.getByText('4 x 300 at 2620, 3-T32').first().waitFor({ timeout: 15000 });
      await page.getByText('8. Counterforts').first().waitFor({ timeout: 10000 });
      await shot('retaining-wall-1b-counterfort');
      await page.getByLabel('Retained height h_r').fill('4000');
      await page.getByLabel('Type of wall').selectOption('cantilever');
      await page.getByText(el.key).first().waitFor({ timeout: 15000 });
    }
    if (el.name === 'staircase') { // the flight on beams at its risers (STR-022), on landings across designed as slabs (STR-056), then along again
      await page.getByLabel('Support of the flight').selectOption('beams');
      await page.getByText('T8 @ 120').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Support of the flight').selectOption('landings_across'); // the landings designed as slabs across (STR-056)
      await page.getByText('T8 @ 220, T8 @ 220').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Support of the flight').selectOption('landings_along');
      await page.getByText(el.key).first().waitFor({ timeout: 10000 });
    }
    if (el.name === 'dog-legged-stair') { // the second flight longer (STR-057): one waist for both, the first flight's bars lighter, then halves again
      await page.getByLabel('Risers in the first flight n_1').fill('7');
      await page.getByText('T8 @ 150').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Risers in the first flight n_1').fill('');
      await page.getByText('T10 @ 110').first().waitFor({ timeout: 10000 });
    }
    if (el.name === 'open-well-stair') { // a longer middle flight (STR-058): a wider well, one thicker waist for the three flights, then 4 again
      await page.getByLabel('Risers in flight 2 n_2').fill('6');
      await page.getByText('T8 @ 150, T10 @ 150, T8 @ 150').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Risers in flight 2 n_2').fill('4');
      await page.getByText(el.key).first().waitFor({ timeout: 10000 });
      // a quarter-turn stair, then four flights round a well (STR-059), then three again
      await page.getByLabel('Flights', { exact: true }).selectOption('2');
      await page.getByText('T10 @ 130, T10 @ 130').first().waitFor({ timeout: 10000 });
      if (await page.getByLabel('Risers in flight 2 n_2').count()) throw new Error('n_2 shows for a quarter-turn stair');
      await page.getByLabel('Flights', { exact: true }).selectOption('4');
      await page.getByText('T8 @ 190, T8 @ 150, T10 @ 150, T8 @ 220').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Flights', { exact: true }).selectOption('3');
      await page.getByText(el.key).first().waitFor({ timeout: 10000 });
    }
    if (el.name === 'stair-across') { // each step cantilevered from a wall (STR-055), then between walls again
      await page.getByLabel('Support of the steps').selectOption('cantilever');
      await page.getByText('2-T8 a step').first().waitFor({ timeout: 10000 });
      await page.getByLabel('Support of the steps').selectOption('walls');
      await page.getByText(el.key).first().waitFor({ timeout: 10000 });
    }
    if (el.name === 'strap-footing') { // one design for two members (STR-028): each bar's total number, the quantities for both
      await page.getByLabel('Number of members').fill('2');
      await page.getByLabel('Marks of the members').fill('S1, S2');
      await page.getByText('Bar schedule', { exact: true }).first().click();
      await page.getByRole('columnheader', { name: 'Total nos.' }).waitFor({ timeout: 10000 });
      await page.getByText('Quantities', { exact: true }).first().click();
      await page.getByText('Concrete, 2 members', { exact: true }).waitFor({ timeout: 10000 });
    }
    await page.keyboard.press('Control+s');
    await page.waitForURL('**/designs/*', { timeout: 10000 });
    await page.getByText(/saved/i).first().waitFor();
    for (const [id, ext] of [['pdf', '.pdf'], ['xlsx', '.xlsx'], ['dxf', '.dxf']]) {
      const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator(`[data-ribbon="${id}"]`).click()]);
      await dl.saveAs(`${out}/export-${el.name}${ext}`);
      console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-${el.name}${ext}`).size);
    }
    if (['continuous', 'dog-legged-stair', 'open-well-stair'].includes(el.name)) { // more views than panels (STR-043, STR-057, STR-058, STR-059): the panel's picker chooses
      await page.locator('select[id^="view-"]').first().selectOption({ label: el.second });
    } else {
      await page.getByText(el.second, { exact: true }).first().click();
    }
    await page.getByText('Bar schedule', { exact: true }).first().click();
    await page.waitForTimeout(500);
    await shot(`${el.name}-2-section-bbs`);
  }

  step('isolated footing with a sloped top, then a stepped one (STR-034)');
  await page.locator('[data-ribbon="project"]').click();
  await page.getByRole('link', { name: /New RCC isolated footing/ }).click();
  await page.getByLabel('Top of the footing').waitFor({ timeout: 15000 });
  if (await page.getByLabel('Depth at the edge D_e').count()) throw new Error('the edge depth shows for a flat top');
  await page.getByLabel('Top of the footing').selectOption('sloped');
  await page.getByLabel('Level top beyond the column').waitFor();
  await page.getByText('2200 x 2050 x 550').first().waitFor({ timeout: 15000 }); // the least concrete: D 550, D_e 150
  await page.getByText('Depth at the edge', { exact: true }).first().waitFor();
  await page.getByText('Section along L', { exact: true }).first().click();
  await page.waitForTimeout(500);
  await shot('footing-3-sloped');
  await page.getByLabel('Top of the footing').selectOption('stepped');
  await page.getByLabel('Upper step beyond the column').waitFor();
  await page.getByText('2200 x 2050 x 650').first().waitFor({ timeout: 15000 });
  await page.getByText('Depth of the lower step', { exact: true }).first().waitFor();
  await page.waitForTimeout(500);
  await shot('footing-4-stepped');

  step('continuous beam by elastic analysis');
  await page.locator('[data-ribbon="project"]').click();
  await page.getByRole('link', { name: /New RCC continuous beam/ }).click();
  await page.getByLabel('Analysis', { exact: true }).waitFor({ timeout: 15000 });
  await page.getByLabel('Analysis', { exact: true }).selectOption('elastic');
  await page.getByLabel('Member mark').fill('CB2');
  await page.getByRole('table', { name: 'Spans', exact: true }).waitFor();
  await page.getByText('Span 1: support 1 to support 2', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Clear span, row 3').fill('5500');
  await page.getByRole('button', { name: 'Add row' }).first().click(); // a fourth span, copying the third
  // span 2 deeper than the rest (STR-048): its stiffness enters the analysis, and the soffit steps at its supports
  await page.getByRole('table', { name: 'Spans of another section' }).locator('xpath=..').getByRole('button', { name: 'Add row' }).click();
  await page.getByLabel('Overall depth D, row 1').fill('650');
  await page.getByLabel('Overall depth D, row 1').press('Tab');
  // more views than drawing panels: each panel picks the one it shows, and its tab follows
  const picker = page.locator('select[id^="view-"]').first(); // the drawing tab in front (a saved layout may have either)
  await picker.locator('option', { hasText: 'Span 4: support 4 to support 5' }).waitFor({ state: 'attached', timeout: 15000 });
  await picker.selectOption({ label: 'Span 3: support 3 to support 4' }); // the soffit steps down over support 3, where span 2 runs through
  await page.getByText('Span 3: support 3 to support 4', { exact: true }).first().waitFor({ timeout: 10000 });
  await page.getByText(/section 300 x 500/).first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(500);
  await shot('continuous-elastic-1-elevation');
  await page.getByText('Charts', { exact: true }).first().click();
  await page.waitForTimeout(600);
  await shot('continuous-elastic-2-charts');
  // deflection and crack width by calculation for every span (STR-068), then the rule again, so that the design saved is as before
  await page.getByLabel('Deflection check').selectOption('calculated');
  await page.getByLabel('Sustained part of the imposed load').waitFor();
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByText(/Deflection and crack width by calculation \(Annex C, Annex F\)/).first().waitFor({ timeout: 15000 });
  await page.getByText(/by Table 25/).first().scrollIntoViewIfNeeded();
  await page.waitForTimeout(400);
  await shot('continuous-elastic-2b-deflection-calculated');
  await page.getByLabel('Deflection check').selectOption('span_depth');
  await page.getByText(/Deflection control \(span to effective depth\)/).first().waitFor({ timeout: 15000 });
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  for (const [id, ext] of [['pdf', '.pdf'], ['xlsx', '.xlsx'], ['dxf', '.dxf']]) {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator(`[data-ribbon="${id}"]`).click()]);
    await dl.saveAs(`${out}/export-continuous-elastic${ext}`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-continuous-elastic${ext}`).size);
  }
  await page.getByText('Bar schedule', { exact: true }).first().click();
  await page.waitForTimeout(500);
  await shot('continuous-elastic-3-bbs');
  const designUrl = page.url(); // the continuous beam's: the standards library's step opens a clause from its calculation

  step('water engineering: a population forecast by the five methods of the CPHEEO manual, saved in the project (WAT-001)');
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Water engineering/ }).click();
  await page.getByRole('link', { name: 'New population forecast' }).click();
  await page.getByLabel('Town or scheme').waitFor({ timeout: 15000 });
  if (await page.getByLabel('Number of members').count()) throw new Error('a population forecast asks for members');
  if (await page.locator('[data-ribbon="xlsx"]').count()) throw new Error('a population forecast offers a bar schedule');
  await page.getByText('Population in 2058', { exact: true }).first().waitFor({ timeout: 15000 }); // the key result, by the mean of the methods
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Population forecast, Sahyadri Nagar/ }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Design period', { exact: true }).fill('20'); // shorter than Table 2.1's 30 years for a distribution system
  await page.getByLabel('Design period', { exact: true }).press('Tab');
  await page.getByText(/Not OK/).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Design period', { exact: true }).fill('30');
  await page.getByLabel('Design period', { exact: true }).press('Tab');
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByRole('heading', { name: /Logistic curve/ }).first().scrollIntoViewIfNeeded({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('16-population-forecast');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-population-forecast.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-population-forecast.pdf`).size);
  }

  step('water engineering: the water demand, its populations taken from the forecast saved (WAT-002)');
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Water engineering/ }).click();
  await page.getByRole('link', { name: 'New water demand' }).click();
  await page.getByLabel('Town or scheme').waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="xlsx"]').count()) throw new Error('a water demand offers a bar schedule');
  await page.getByText('Average daily demand in 2058', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Resident, row 3').fill('1'); // replaced by the forecast's figure when it is taken
  await page.getByRole('button', { name: 'Take from a population forecast' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'Populations taken from Population forecast Sahyadri Nagar R0' }).waitFor({ timeout: 15000 });
  {
    const taken = [await page.getByLabel('Year, row 3').inputValue(), await page.getByLabel('Resident, row 3').inputValue(),
      await page.getByLabel('Floating, row 3').inputValue(), await page.getByLabel('Source of the populations').inputValue()];
    if (taken.join('|') !== '2058|187926|4000|Population forecast Sahyadri Nagar R0') throw new Error(`the forecast's figures were not taken: ${taken}`);
  }
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Water demand, Sahyadri Nagar/ }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Per capita supply', { exact: true }).fill('120'); // below Table 2.2's 135 lpcd for a city with sewerage
  await page.getByLabel('Per capita supply', { exact: true }).press('Tab');
  await page.getByText(/Not OK/).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Per capita supply', { exact: true }).fill('');
  await page.getByLabel('Per capita supply', { exact: true }).press('Tab');
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByRole('heading', { name: /Peak flow in the distribution system/ }).first().scrollIntoViewIfNeeded({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('17-water-demand');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-water-demand.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-water-demand.pdf`).size);
  }

  step('water engineering: the transmission main, its demand taken from the water demand saved (WAT-010)');
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Water engineering/ }).click();
  await page.getByRole('link', { name: 'New transmission main' }).click();
  await page.getByLabel('Main', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="dxf"]').count()) throw new Error('a transmission main offers a drawing');
  await page.getByText('Diameter adopted', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Demand, row 3').fill('1'); // replaced by the water demand's figure when it is taken
  await page.getByRole('button', { name: 'Take from a water demand' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'Demand served taken from Water demand Sahyadri Nagar R0' }).waitFor({ timeout: 15000 });
  {
    const taken = [await page.getByLabel('Year, row 3').inputValue(), (await page.getByLabel('Demand, row 3').inputValue()).slice(0, 6),
      await page.getByLabel('Source of the demand').inputValue()];
    if (taken.join('|') !== '2058|30.423|Water demand Sahyadri Nagar R0') throw new Error(`the demand's figures were not taken: ${taken}`);
  }
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Hydraulic gradient, Sahyadri Nagar rising main/ }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Surge protection').selectOption('none'); // a pump trip unprotected: 165 m of surge
  await page.getByText(/Not OK/).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Surge protection').selectOption('limited');
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByRole('heading', { name: /Water hammer/ }).first().scrollIntoViewIfNeeded({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('18-transmission-main');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-transmission-main.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-transmission-main.pdf`).size);
  }

  step('water engineering: the service reservoir, its demand taken from the water demand saved (WAT-020)');
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Water engineering/ }).click();
  await page.getByRole('link', { name: 'New service reservoir' }).click();
  await page.getByLabel('Reservoir', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="dxf"]').count()) throw new Error('a service reservoir offers a drawing');
  await page.getByText('Capacity required', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Fire provision, row 2').fill('1'); // replaced by the water demand's figure when it is taken
  await page.getByRole('button', { name: 'Take from a water demand' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'Demand taken from Water demand Sahyadri Nagar R0' }).waitFor({ timeout: 15000 });
  {
    const taken = [await page.getByLabel('Year, row 2').inputValue(), await page.getByLabel('Demand, row 2').inputValue(),
      await page.getByLabel('Fire provision, row 2').inputValue(), await page.getByLabel('Source of the demand').inputValue()];
    if (taken.join('|') !== '2043|24.803|1232.14|Water demand Sahyadri Nagar R0') throw new Error(`the demand's figures were not taken: ${taken}`);
  }
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Mass curve, Sahyadri Nagar MBR/ }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Design year').fill('2035'); // seven years after the first stage: short of Table 2.1's 15
  await page.getByLabel('Design year').press('Tab');
  await page.getByText(/Not OK/).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Design year').fill('2043');
  await page.getByLabel('Design year').press('Tab');
  await page.getByText('3 of 3 checks OK').first().waitFor({ timeout: 15000 }); // OK again at 2043
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByRole('heading', { name: /Balancing storage/ }).first().scrollIntoViewIfNeeded({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('19-service-reservoir');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-service-reservoir.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-service-reservoir.pdf`).size);
  }

  step('water engineering: the intake well, its demand taken from the water demand saved (WAT-021)');
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Water engineering/ }).click();
  await page.getByRole('link', { name: 'New intake well' }).click();
  await page.getByLabel('Intake well', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="xlsx"]').count()) throw new Error('an intake well offers a bar schedule');
  await page.getByText('Inside diameter', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Demand, row 3').fill('1'); // replaced by the water demand's figure when it is taken
  await page.getByRole('button', { name: 'Take from a water demand' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'Demand taken from Water demand Sahyadri Nagar R0' }).waitFor({ timeout: 15000 });
  {
    const taken = [await page.getByLabel('Year, row 3').inputValue(), await page.getByLabel('Demand, row 3').inputValue(),
      await page.getByLabel('Source of the demand').inputValue()];
    if (taken.join('|') !== '2058|30.423|Water demand Sahyadri Nagar R0') throw new Error(`the demand's figures were not taken: ${taken}`);
  }
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Entrance velocity as the river rises, Sahyadri Nagar intake/ }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Width of a port').fill('0.8'); // too narrow: 0.194 m/s through the screens
  await page.getByLabel('Width of a port').press('Tab');
  await page.getByText(/Not OK/).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Width of a port').fill('');
  await page.getByLabel('Width of a port').press('Tab');
  await page.getByText('8 of 8 checks OK').first().waitFor({ timeout: 15000 }); // sized again
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByRole('heading', { name: /Ports and screens/ }).first().scrollIntoViewIfNeeded({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('20-intake-well');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-intake-well.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-intake-well.pdf`).size);
  }

  step('water engineering: the distribution network, solved in the request (WAT-030)');
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Water engineering/ }).click();
  await page.getByRole('link', { name: 'New distribution network' }).click();
  await page.getByLabel('Network', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="xlsx"]').count()) throw new Error('a distribution network offers a bar schedule');
  await page.getByText('Least residual head, junction 11', { exact: true }).first().waitFor({ timeout: 15000 });
  {
    const pipes = page.getByRole('table', { name: 'Pipes', exact: true });
    await pipes.getByLabel('Nominal, row 14').fill('100'); // below the least size for the town, and short of head at the far end
    await pipes.getByLabel('Nominal, row 14').press('Tab');
    await page.getByText(/Not OK/).first().waitFor({ timeout: 15000 });
    await page.getByText('Least residual head, junction 11', { exact: true }).first().waitFor({ timeout: 15000 });
    await pipes.getByLabel('Nominal, row 14').fill('150');
    await pipes.getByLabel('Nominal, row 14').press('Tab');
    await page.getByText('4 of 4 checks OK').first().waitFor({ timeout: 15000 }); // OK again
  }
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Gradient to the critical junction, Sahyadri Nagar zone 1/ }).first().waitFor({ timeout: 15000 });
  await page.getByText('Calculation', { exact: true }).first().click();
  {
    const table = page.getByRole('table', { name: /^Pipes at the peak/ });
    await table.waitFor({ timeout: 15000 });
    // the section's heading at the top of the panel, so the table's title and columns show
    await page.getByRole('heading', { name: 'Pipes', exact: true }).first().evaluate((e) => e.scrollIntoView({ block: 'start' }));
    const first = await table.getByRole('row').nth(1).textContent();
    if (!/^112300300\.01401,50056\.220\.80/.test(first)) throw new Error(`the first pipe's row reads ${first}`);
  }
  await page.waitForTimeout(600);
  await shot('21-distribution-network');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-distribution-network.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-distribution-network.pdf`).size);
  }

  step('water engineering: the network written as an EPANET file, and a zone read from one (WAT-040)');
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="export-epanet"]').click()]);
    await dl.saveAs(`${out}/export-distribution-network.inp`);
    const inp = require('fs').readFileSync(`${out}/export-distribution-network.inp`, 'utf8');
    if (!/^\[TITLE\]\n/.test(inp) || !inp.includes('\n[JUNCTIONS]\n') || !inp.includes('\n[END]\n')) throw new Error(`the EPANET file reads ${inp.slice(0, 300)}`);
    if (!/^distribution_network_.*_R0\.inp$/.test(dl.suggestedFilename())) throw new Error(`the EPANET file is named ${dl.suggestedFilename()}`);
    console.log('download', dl.suggestedFilename(), inp.length);
  }
  {
    // an illustrative zone of the town as its EPANET model holds it: a day's pattern of demand, a tank, a closed pipe and two pipes of
    // 100 mm, below the least size for the town
    const zonePath = `${out}/zone-2.inp`;
    require('fs').writeFileSync(zonePath, ZONE_2);
    const [chooser] = await Promise.all([page.waitForEvent('filechooser', { timeout: 10000 }), page.locator('[data-ribbon="import-epanet"]').click()]);
    await chooser.setFiles(zonePath);
    const dialog = page.getByRole('dialog', { name: 'EPANET network (INP) read' });
    await dialog.waitFor({ timeout: 15000 });
    await dialog.getByText('9 junctions, 2 reservoirs (1 tank among them) and 12 pipes', { exact: true }).waitFor();
    await dialog.getByText(/^Each junction's draw at 6:00 into the 24:00 simulation, the period of greatest demand: 41\.36 L\/s together$/).waitFor();
    await dialog.getByText('Left out: pipe P-11, closed.', { exact: true }).waitFor();
    await page.getByText('Least residual head, junction J-7', { exact: true }).first().waitFor({ timeout: 15000 });
    await page.getByText(/Not OK/).first().waitFor({ timeout: 15000 });
    await page.waitForTimeout(600);
    await shot('22-epanet-import');
    await dialog.getByRole('button', { name: 'Close' }).click();
    await page.getByText('Pipes P-10 and P-12 are smaller than the least size of 150 mm for the town.').first().waitFor({ timeout: 15000 });
    const pipes = page.getByRole('table', { name: 'Pipes', exact: true });
    if (await pipes.getByLabel('Pipe, row 11').inputValue() !== 'P-12') throw new Error('the closed pipe P-11 was not left out');
    for (const row of [10, 11]) await pipes.getByLabel(`Nominal, row ${row}`).fill('150');
    await pipes.getByLabel('Nominal, row 11').press('Tab');
    await page.getByText('4 of 4 checks OK').first().waitFor({ timeout: 15000 });
    await page.getByText('Least residual head, junction J-7', { exact: true }).first().waitFor({ timeout: 15000 });
    await page.keyboard.press('Control+s');
    await page.getByText('Saved as revision R1').first().waitFor({ timeout: 15000 });
  }

  step('water engineering: the pump selection, its demand, main and levels taken from the designs saved (WAT-050)');
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Water engineering/ }).click();
  await page.getByRole('link', { name: 'New pump selection' }).click();
  await page.getByLabel('Pumping station', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="dxf"]').count()) throw new Error('a pump selection offers a drawing');
  await page.getByText('Duty flow', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Demand, row 2').fill('1'); // replaced by the water demand's figure when it is taken
  await page.getByRole('button', { name: 'Take from a water demand' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'Demand taken from Water demand Sahyadri Nagar R0' }).waitFor({ timeout: 15000 });
  // the main's figures fill the fields its source names (D97); the sump's or the intake's levels likewise
  await page.getByLabel('Bore of the main').fill('500'); // replaced by the bore of the main adopted when it is taken
  await page.getByRole('button', { name: 'Take from a transmission main' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar rising main, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'The figures of Transmission main Sahyadri Nagar rising main R0 taken' }).waitFor({ timeout: 15000 });
  {
    const taken = [await page.getByLabel('Bore of the main').inputValue(), await page.getByLabel('Length of the main').inputValue(),
      await page.getByLabel('Source of the main').inputValue()];
    if (taken.join('|') !== '600|4200|Transmission main Sahyadri Nagar rising main R0') throw new Error(`the main's figures were not taken: ${taken}`);
  }
  await page.getByRole('button', { name: 'Take from a service reservoir' }).waitFor();
  await page.getByRole('button', { name: 'Take from an intake well' }).waitFor();
  await page.getByText('17 of 17 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByLabel("Pump's centreline").fill('562'); // a suction lift of 4.5 m: too little NPSH with the sump low
  await page.getByText('15 of 17 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByLabel("Pump's centreline").fill('556.5');
  await page.getByText('17 of 17 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Head and flow, Sahyadri Nagar clear water pumps/ }).first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('23-pump-selection');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-pump-selection.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-pump-selection.pdf`).size);
  }

  step('water engineering: the treatment plant, its demand taken from the water demand saved (WAT-060)');
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Water engineering/ }).click();
  await page.getByRole('link', { name: 'New water treatment plant' }).click();
  await page.getByLabel('Treatment plant', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="xlsx"]').count()) throw new Error('a treatment plant offers a bar schedule');
  await page.getByText('38 of 38 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByLabel('Demand, row 2').fill('1'); // replaced by the water demand's figure when it is taken
  await page.getByRole('button', { name: 'Take from a water demand' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'Demand taken from Water demand Sahyadri Nagar R0' }).waitFor({ timeout: 15000 });
  {
    const taken = [await page.getByLabel('Year, row 2').inputValue(), await page.getByLabel('Demand, row 2').inputValue(),
      await page.getByLabel('Source of the demand').inputValue()];
    if (taken.join('|') !== '2043|24.803|Water demand Sahyadri Nagar R0') throw new Error(`the demand's figures were not taken: ${taken}`);
  }
  await page.getByText('38 of 38 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByLabel('Diameter of a clariflocculator').fill('24'); // too small: 44.8 m3/m2/day on the clarifier, 1.9 hours
  await page.getByLabel('Diameter of a clariflocculator').press('Tab');
  await page.getByText('36 of 38 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByLabel('Diameter of a clariflocculator').fill('');
  await page.getByLabel('Diameter of a clariflocculator').press('Tab');
  await page.getByText('38 of 38 checks OK').first().waitFor({ timeout: 15000 }); // sized again
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Demand and the plant's capacity, Sahyadri Nagar treatment plant/ }).first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('30-treatment-plant');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-treatment-plant.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-treatment-plant.pdf`).size);
  }

  step("water engineering: the network simulated through the day, its pump started and stopped by the reservoir's level (WAT-041)");
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Water engineering/ }).click();
  await page.getByRole('link', { name: 'New extended period simulation' }).click();
  await page.getByLabel('Network', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="xlsx"]').count()) throw new Error('a simulation offers a bar schedule');
  await page.getByText('8 of 8 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByText('Least residual head, junction 11 at 8:37 h', { exact: true }).first().waitFor({ timeout: 15000 });
  {
    // the pump's controls: P1 started with the reservoir down to 1.5 m, stopped at 4.5 m
    const controls = page.getByRole('table', { name: 'Controls', exact: true });
    const rows = [1, 2].map((r) => Promise.all([controls.getByLabel(`Link, row ${r}`).inputValue(), controls.getByLabel(`Value, row ${r}`).inputValue()]));
    const got = (await Promise.all(rows)).map((r) => r.join(' ')).join(', ');
    if (got !== 'P1 1.5, P1 4.5') throw new Error(`the pump's controls read ${got}`);
  }
  await page.getByLabel('Storeys served').fill('3'); // 17 m of residual head asked: junction 11 has 15.92 m at the morning's peak
  await page.getByLabel('Storeys served').press('Tab');
  await page.getByText('7 of 8 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByLabel('Storeys served').fill('2');
  await page.getByLabel('Storeys served').press('Tab');
  await page.getByText('8 of 8 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Tanks' levels, Sahyadri Nagar zone 1/ }).first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('31-network-simulation');
  await page.getByText('Calculation', { exact: true }).first().click();
  {
    const table = page.getByRole('table', { name: /^What changed and when/ });
    await table.waitFor({ timeout: 15000 });
    const rows = (await table.getByRole('row').allTextContents()).join(' | ');
    if (!rows.includes('Pump P1 open: control 1, tank 1 at or below 1.5 m')) throw new Error(`the events read ${rows}`);
  }
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-network-simulation.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-network-simulation.pdf`).size);
  }
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="export-epanet"]').click()]);
    await dl.saveAs(`${out}/export-network-simulation.inp`);
    const inp = require('fs').readFileSync(`${out}/export-network-simulation.inp`, 'utf8');
    if (!inp.includes('\n[PUMPS]\n') || !inp.includes(' LINK P1 OPEN IF NODE 1 BELOW 1.5\n') || !inp.includes('\n[END]\n')) {
      throw new Error(`the EPANET file reads ${inp.slice(0, 300)}`);
    }
    console.log('download', dl.suggestedFilename(), inp.length);
  }
  {
    // zone 2 from the town's EPANET model, simulated through its day: its tank filled by gravity stands full through the night
    const [chooser] = await Promise.all([page.waitForEvent('filechooser', { timeout: 10000 }), page.locator('[data-ribbon="import-epanet"]').click()]);
    await chooser.setFiles(`${out}/zone-2.inp`);
    const dialog = page.getByRole('dialog', { name: 'EPANET network (INP) read' });
    await dialog.waitFor({ timeout: 15000 });
    await dialog.getByText('9 junctions, 1 reservoir, 1 tank and 13 pipes; no pumps or valves', { exact: true }).waitFor();
    await dialog.getByText('Left out: the minor losses of pipe P-13.', { exact: true }).waitFor();
    await dialog.getByRole('button', { name: 'Close' }).click();
    await page.getByText('Least residual head, junction J-7 at 0:00 h', { exact: true }).first().waitFor({ timeout: 15000 });
    await page.getByText(/^Tank ESR-2 stands full for 14\.80 h, the water sent to it shut off as a float valve would shut it\./).first().waitFor({ timeout: 15000 });
    await page.getByText('Pipes P-10, P-11 and P-12 are smaller than the least size of 150 mm for the town.').first().waitFor({ timeout: 15000 });
    await page.keyboard.press('Control+s');
    await page.getByText('Saved as revision R1').first().waitFor({ timeout: 15000 });
  }

  step('sewerage engineering: the sewer network, its supply per head and years taken from the water demand saved (SEW-001)');
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Sewerage engineering/ }).click();
  await page.getByRole('link', { name: 'New sewer network' }).click();
  await page.getByLabel('Network', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="xlsx"]').count()) throw new Error('a sewer network offers a bar schedule');
  if (await page.locator('[data-ribbon="dxf"]').count()) throw new Error('a sewer network offers a drawing');
  await page.getByText('10 of 10 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByLabel('Water supplied per head', { exact: true }).fill('1'); // replaced by the water demand's figure when it is taken
  await page.getByRole('button', { name: 'Take from a water demand' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'The figures of Water demand Sahyadri Nagar R0 taken' }).waitFor({ timeout: 15000 });
  {
    const fields = ['Water supplied per head', 'First year of the scheme', 'Design year', 'Population in the first year', 'Source of the supply'];
    const taken = await Promise.all(fields.map((f) => page.getByLabel(f, { exact: true }).inputValue()));
    if (taken.join('|') !== '135|2028|2058|64.44|Water demand Sahyadri Nagar R0') throw new Error(`the demand's figures were not taken: ${taken}`);
  }
  await page.getByText('10 of 10 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByText('Design peak flow at the outfall MH12, 2058', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Greatest depth to the invert', { exact: true }).fill('1.5'); // MH8 is 1.87 m deep, where branch B drops in
  await page.getByLabel('Greatest depth to the invert', { exact: true }).press('Tab');
  await page.getByText('9 of 10 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByLabel('Greatest depth to the invert', { exact: true }).fill('6');
  await page.getByLabel('Greatest depth to the invert', { exact: true }).press('Tab');
  await page.getByText('10 of 10 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Longitudinal section of the main sewer, Sahyadri Nagar sewer zone 1/ }).first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('32-sewer-network');
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByText('Drop connection: reach 18 into MH8 (0.66 m).', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-sewer-network.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-sewer-network.pdf`).size);
  }

  step('sewerage engineering: the manhole schedule, the network taken as laid from the sewer network saved (SEW-002, D104)');
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Sewerage engineering/ }).click();
  await page.getByRole('link', { name: 'New manhole schedule' }).click();
  await page.getByLabel('Network', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="xlsx"]').count()) throw new Error('a manhole schedule offers a bar schedule');
  if (await page.locator('[data-ribbon="dxf"]').count()) throw new Error('a manhole schedule offers a drawing');
  await page.getByText('9 of 9 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByLabel('Source of the network', { exact: true }).fill('Entered'); // replaced by the network's name when it is taken
  await page.getByLabel('Ground, row 8').fill('590'); // MH8 4.6 m deeper: replaced by the network's level when it is taken
  await page.getByLabel('Ground, row 8').press('Tab');
  await page.getByText('1500 mm dia', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByRole('button', { name: 'Take from a sewer network' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar sewer zone 1, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'The figures of Sewer network Sahyadri Nagar sewer zone 1 R0 taken' }).waitFor({ timeout: 15000 });
  {
    const taken = [await page.getByLabel('Source of the network', { exact: true }).inputValue(), await page.getByLabel('Ground, row 8').inputValue()];
    if (taken.join('|') !== 'Sewer network Sahyadri Nagar sewer zone 1 R0|585.42') throw new Error(`the network was not taken: ${taken}`);
  }
  await page.getByText('9 of 9 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByText('19 circular 900 mm dia, 2 circular 1200 mm dia', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByText('Drop connection: reach 18 into MH8 (0.66 m).', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByText('Quantities', { exact: true }).first().click(); // a calculation that reports quantities has the panel (D104)
  await page.getByText('RCC pipes of 200 mm bore', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByText('Excavation in trenches, 0 to 1.5 m deep', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('33-manhole-schedule');
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-manhole-schedule.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-manhole-schedule.pdf`).size);
  }

  step("sewerage engineering: the sewage pumping station, its inflow, years and levels taken from the sewer network's outfall (SEW-020)");
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Sewerage engineering/ }).click();
  await page.getByRole('link', { name: 'New sewage pumping station' }).click();
  await page.getByLabel('Pumping station', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="xlsx"]').count()) throw new Error('a sewage pumping station offers a bar schedule');
  if (await page.locator('[data-ribbon="dxf"]').count()) throw new Error('a sewage pumping station offers a drawing');
  await page.getByText('19 of 19 checks OK').first().waitFor({ timeout: 15000 });
  // a first year's peak of 30 L/s: the pumps' design flow beyond what the pump delivers; replaced by the network's when it is taken
  await page.getByLabel('Peak flow, first year', { exact: true }).fill('30');
  await page.getByLabel('Peak flow, first year', { exact: true }).press('Tab');
  await page.getByText('18 of 19 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByRole('button', { name: 'Take from a sewer network' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar sewer zone 1, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'The figures of Sewer network Sahyadri Nagar sewer zone 1 R0 taken' }).waitFor({ timeout: 15000 });
  {
    const fields = ['Source of the inflow', 'Peak flow, first year', 'Average flow, first year', 'Invert of the incoming sewer'];
    const taken = await Promise.all(fields.map((f) => page.getByLabel(f, { exact: true }).inputValue()));
    if (taken.join('|') !== 'Sewer network Sahyadri Nagar sewer zone 1 R0|21.421|7.163|583.1') throw new Error(`the outfall was not taken: ${taken}`);
  }
  await page.getByText('19 of 19 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByText('3 m dia, 2.85 m deep', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByText(/^Unprotected, the surge would be 120\.6 m\./).first().waitFor({ timeout: 15000 });
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Head and flow, Sahyadri Nagar zone 1 pumping station/ }).first().waitFor({ timeout: 15000 });
  await page.getByRole('img', { name: /Cycle of the lead pump, Sahyadri Nagar zone 1 pumping station/ }).first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('34-sewage-pumping-station');
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-sewage-pumping-station.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-sewage-pumping-station.pdf`).size);
  }

  step("sewerage engineering: the sewage treatment plant, its inflow, years, populations and level taken from the sewer network's outfall (SEW-010)");
  await page.getByRole('navigation', { name: 'Modules' }).getByRole('link', { name: /Sewerage engineering/ }).click();
  await page.getByRole('link', { name: 'New sewage treatment plant' }).click();
  await page.getByLabel('Treatment plant', { exact: true }).waitFor({ timeout: 15000 });
  if (await page.locator('[data-ribbon="xlsx"]').count()) throw new Error('a sewage treatment plant offers a bar schedule');
  if (await page.locator('[data-ribbon="dxf"]').count()) throw new Error('a sewage treatment plant offers a drawing');
  await page.getByText('30 of 30 checks OK').first().waitFor({ timeout: 15000 });
  // a first year's average of 2 L/s: too little over the proportional weirs' base; replaced by the network's when it is taken
  await page.getByLabel('Average flow, first year', { exact: true }).fill('2');
  await page.getByLabel('Average flow, first year', { exact: true }).press('Tab');
  await page.getByText('29 of 30 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByRole('button', { name: 'Take from a sewer network' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar sewer zone 1, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'The figures of Sewer network Sahyadri Nagar sewer zone 1 R0 taken' }).waitFor({ timeout: 15000 });
  {
    const fields = ['Source of the inflow', 'Average flow, first year', 'Population, first year', 'Population, design year', 'Level of the site'];
    const taken = await Promise.all(fields.map((f) => page.getByLabel(f, { exact: true }).inputValue()));
    if (taken.join('|') !== 'Sewer network Sahyadri Nagar sewer zone 1 R0|7.163|5703|8850|584.35') throw new Error(`the outfall was not taken: ${taken}`);
  }
  await page.getByText('30 of 30 checks OK').first().waitFor({ timeout: 15000 });
  await page.getByText('2 of 10.8 x 5.4 x 4 m', { exact: true }).first().waitFor({ timeout: 15000 });
  await page.getByText(/calls for the effluent to be disinfected after the secondary tanks/).first().waitFor({ timeout: 15000 });
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Inflow and the plant's capacity, Sahyadri Nagar zone 1 treatment plant/ }).first().waitFor({ timeout: 15000 });
  await page.getByRole('img', { name: /Opening of the proportional weir, Sahyadri Nagar zone 1 treatment plant/ }).first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('35-sewage-treatment-plant');
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('[data-ribbon="pdf"]').click()]);
    await dl.saveAs(`${out}/export-sewage-treatment-plant.pdf`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-sewage-treatment-plant.pdf`).size);
  }

  step('structural: the rectangular water tank, its plan and levels taken from the service reservoir saved (STR-024)');
  await page.locator('[data-ribbon="project"]').click();
  await page.getByRole('link', { name: /New RCC rectangular water tank/ }).click();
  await page.getByLabel('Tank mark', { exact: true }).waitFor({ timeout: 15000 });
  await page.getByText('95 of 95 checks OK').first().waitFor({ timeout: 30000 });
  // the plan and the levels fill the fields the reservoir's figures name (D97), taken only from a rectangular one on the ground
  await page.getByLabel('Length of a compartment', { exact: true }).fill('30'); // replaced by the reservoir's length when it is taken
  await page.getByRole('button', { name: 'Take from a service reservoir' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar MBR, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'The figures of Service reservoir Sahyadri Nagar MBR R0 taken' }).waitFor({ timeout: 15000 });
  {
    const taken = [];
    for (const label of ['Compartments', 'Length of a compartment', 'Width of a compartment', 'Full supply level', 'Ground outside the tank',
      'Source of the plan and levels']) taken.push(await page.getByLabel(label, { exact: true }).inputValue());
    if (taken.join('|') !== '2|32.7|21.8|610|606|Service reservoir Sahyadri Nagar MBR R0') throw new Error(`the reservoir's figures were not taken: ${taken}`);
  }
  await page.getByText('95 of 95 checks OK').first().waitFor({ timeout: 30000 });
  await page.getByLabel('Outer walls', { exact: true }).fill('200'); // too thin for 4.8 m of water: no bars pass the outer walls' inner faces
  await page.getByText('87 of 95 checks OK').first().waitFor({ timeout: 30000 });
  await page.getByText(/Not OK/).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Outer walls', { exact: true }).fill('450');
  await page.getByText('95 of 95 checks OK').first().waitFor({ timeout: 30000 });
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Vertical moment up the walls, Sahyadri Nagar MBR/ }).first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('24-rectangular-tank-charts');
  await page.getByText('Section A-A across the compartments', { exact: true }).first().click();
  await page.waitForTimeout(600);
  await shot('25-rectangular-tank-section');
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByRole('heading', { name: /The walls analysed as plates/ }).first().scrollIntoViewIfNeeded({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('26-rectangular-tank-calculation');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  for (const [id, ext] of [['pdf', '.pdf'], ['xlsx', '.xlsx'], ['dxf', '.dxf']]) {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 30000 }), page.locator(`[data-ribbon="${id}"]`).click()]);
    await dl.saveAs(`${out}/export-rectangular-tank${ext}`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-rectangular-tank${ext}`).size);
  }

  step('structural: the circular water tank, the rectangular reservoir refused as its plan, its wall a cylindrical shell (STR-073)');
  await page.locator('[data-ribbon="project"]').click();
  await page.getByRole('link', { name: /New RCC circular water tank/ }).click();
  await page.getByLabel('Tank mark', { exact: true }).waitFor({ timeout: 15000 });
  await page.getByText('78 of 78 checks OK').first().waitFor({ timeout: 30000 });
  // the reservoir saved is rectangular: its figures are refused, the form saying why (D98) and keeping its own
  await page.getByRole('button', { name: 'Take from a service reservoir' }).click();
  await page.getByRole('radio', { name: /Sahyadri Nagar MBR, R0/ }).check();
  await page.getByRole('button', { name: 'Take the figures' }).click();
  await page.getByRole('alert').filter({ hasText: 'That service reservoir cannot be taken: it is rectangular or elevated' }).waitFor({ timeout: 15000 });
  if (await page.getByLabel('Diameter', { exact: true }).inputValue() !== '30.2') throw new Error('a refused reservoir changed the diameter');
  // the reservoir's two compartments as two circular tanks alike: the members of one design (D99)
  await page.getByLabel('Number of members', { exact: true }).fill('2');
  await page.getByLabel('Wall', { exact: true }).fill('150'); // too thin for the moment at its foot: no extra bars there pass
  await page.getByText('82 of 84 checks OK').first().waitFor({ timeout: 30000 });
  await page.getByText(/Not OK/).first().waitFor({ timeout: 15000 });
  await page.getByLabel('Wall', { exact: true }).fill('400');
  await page.getByText('78 of 78 checks OK').first().waitFor({ timeout: 30000 });
  await page.getByText('Charts', { exact: true }).first().click();
  await page.getByRole('img', { name: /Ring tension up the wall, Sahyadri Nagar MBR/ }).first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('27-circular-tank-charts');
  await page.getByText('Section A-A through the tank', { exact: true }).first().click();
  await page.waitForTimeout(600);
  await shot('28-circular-tank-section');
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByText(/The design is for 2 members: the calculation is for each of them/).first().waitFor({ timeout: 15000 });
  await page.getByRole('heading', { name: /The wall analysed as a cylindrical shell/ }).first().scrollIntoViewIfNeeded({ timeout: 15000 });
  await page.waitForTimeout(600);
  await shot('29-circular-tank-calculation');
  await page.keyboard.press('Control+s');
  await page.waitForURL('**/designs/*', { timeout: 10000 });
  await page.getByText(/saved/i).first().waitFor();
  for (const [id, ext] of [['pdf', '.pdf'], ['xlsx', '.xlsx'], ['dxf', '.dxf']]) {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 30000 }), page.locator(`[data-ribbon="${id}"]`).click()]);
    await dl.saveAs(`${out}/export-circular-tank${ext}`);
    console.log('download', dl.suggestedFilename(), require('fs').statSync(`${out}/export-circular-tank${ext}`).size);
  }

  step('quantity estimation: a schedule of rates, a rate analysis and an estimate');
  const fs = require('fs');
  const sorPath = `${out}/illustrative-sor.csv`;
  fs.writeFileSync(sorPath, [
    'Illustrative schedule of rates: made up for this walkthrough, not an official schedule',
    'Code,Description,Unit,Rate',
    ',Chapter 2: Earth work,,',
    '2.6,"Earth work in excavation by mechanical means over areas, in all kinds of soil, disposal up to 50 m lead and 1.5 m lift",cum,212.40',
    ',Chapter 5: Concrete work,,',
    '5.1,"Providing and laying in position cement concrete of specified grade, excluding centering and shuttering, up to plinth level",,',
    '5.1.2,M20 grade,cum,"7,240.00"',
    '5.9,Centering and shuttering including strutting and removal of form for foundations and footings,sqm,318.60',
    '5.22,"Steel reinforcement for R.C.C. work including straightening, cutting, bending, placing in position and binding",kg,96.75',
    ',Basic rates,,',
    'B.1,Cement in 50 kg bags,bag,410.00',
  ].join('\n') + '\n');
  await page.keyboard.press('Alt+4');
  await page.getByRole('heading', { name: 'Quantity estimation' }).waitFor();
  await page.getByRole('button', { name: 'Import a schedule' }).click();
  const imp = page.getByRole('dialog', { name: 'Import a schedule of rates' });
  await imp.getByLabel('Title').fill('Illustrative schedule 2026');
  await imp.getByLabel('Authority').fill('Illustrative');
  await imp.getByLabel('State').fill('Gujarat');
  await imp.getByLabel('Year').fill('2026');
  await page.getByLabel('Schedule of rates file').setInputFiles(sorPath);
  await imp.getByRole('button', { name: 'Import', exact: true }).click();
  await imp.getByText(/5 items imported/).waitFor({ timeout: 10000 });
  await shot('e1-schedule-imported');
  await imp.getByRole('button', { name: 'Done' }).click();

  await page.getByRole('button', { name: 'New rate analysis' }).click();
  const ra = page.getByRole('dialog', { name: 'New rate analysis' });
  await ra.getByRole('textbox', { name: 'Item', exact: true }).fill('Plain cement concrete 1:4:8 (illustrative)');
  await ra.getByRole('textbox', { name: 'Unit', exact: true }).fill('cum');
  await ra.getByLabel('Basic rate from a schedule, line 1').click();
  const basic = page.getByRole('dialog', { name: 'Take a basic rate from a schedule' });
  await basic.getByLabel('Search by code or words').fill('cement in 50');
  await basic.getByRole('button', { name: 'Add item B.1' }).click();
  await ra.getByText('Illustrative schedule 2026, item B.1').waitFor();
  await ra.getByLabel('Quantity, line 1').fill('3.4');
  await ra.getByRole('button', { name: 'Add line' }).click();
  await ra.getByRole('combobox').nth(1).click();
  await page.getByRole('option', { name: 'Labour' }).click();
  await ra.getByLabel('Description, line 2').fill('Mason and labour, per cum');
  await ra.getByLabel('Quantity, line 2').fill('1');
  await ra.getByLabel('Rate, line 2').fill('1250');
  await ra.getByText('Rate per cum').waitFor({ timeout: 10000 });
  await shot('e2-rate-analysis');
  await ra.getByRole('button', { name: 'Save' }).click();
  await page.getByRole('button', { name: 'Plain cement concrete 1:4:8 (illustrative)', exact: true }).waitFor();
  await page.getByRole('cell', { name: '3,071.01' }).waitFor(); // 3.4 x 410 + 1250 = 2644; water 26.44; 15 % of 2670.44 = 400.57
  // an estimate item priced from the analysis (EST-010), to be offered its new rate when the analysis is repriced
  await page.getByRole('button', { name: 'New estimate' }).click();
  const ce = page.getByRole('dialog', { name: 'New estimate' });
  await ce.getByLabel('Project').click();
  await page.getByRole('option', { name: /Ward 12 Community Hall/ }).first().click();
  await ce.getByLabel('Estimate title').fill('Rate check');
  await ce.getByRole('button', { name: 'Create' }).click();
  await page.waitForURL('**/estimates/*');
  await page.getByRole('heading', { name: 'Rate check' }).waitFor();
  const rateCheckUrl = page.url();
  await page.getByRole('button', { name: 'Add item' }).click();
  await page.getByRole('menuitem', { name: 'From a rate analysis' }).click();
  const pa = page.getByRole('dialog', { name: 'Add an item from a rate analysis' });
  await pa.getByRole('button', { name: 'Add Plain cement concrete 1:4:8 (illustrative)' }).click();
  await pa.getByRole('button', { name: 'Close' }).click();
  await page.getByLabel('Quantity from, item 1').selectOption('direct');
  await page.getByLabel('Quantity, item 1').fill('2');
  await page.getByRole('cell', { name: '6,142.02' }).first().waitFor({ timeout: 10000 }); // 2 x 3071.01
  await page.waitForTimeout(500);
  await page.keyboard.press('Control+s');
  await page.getByText('Estimate saved').first().waitFor({ timeout: 10000 });
  await page.getByText('Rate analysis Plain cement concrete 1:4:8 (illustrative)').waitFor({ timeout: 10000 });
  await page.keyboard.press('Alt+4');
  await page.getByRole('heading', { name: 'Quantity estimation' }).waitFor();

  // the next year's schedule raises cement to 425 a bag: the analysis follows it by the item's code
  const sor27 = `${out}/illustrative-sor-2027.csv`;
  fs.writeFileSync(sor27, 'Code,Description,Unit,Rate\nB.1,Cement in 50 kg bags,bag,425.00\n5.1.2,M20 grade concrete up to plinth level,cum,"7,410.00"\n');
  await page.getByRole('button', { name: 'Import a schedule' }).click();
  await imp.getByLabel('Title').fill('Illustrative schedule 2027');
  await page.getByLabel('Schedule of rates file').setInputFiles(sor27);
  await imp.getByRole('button', { name: 'Import', exact: true }).click();
  await imp.getByText(/2 items imported/).waitFor({ timeout: 10000 });
  await imp.getByRole('button', { name: 'Done' }).click();
  await page.getByRole('button', { name: 'Reprice from a schedule' }).click();
  const rp = page.getByRole('dialog', { name: 'Reprice rate analyses from a schedule' });
  await rp.getByLabel('Schedule').click();
  await page.getByRole('option', { name: 'Illustrative schedule 2027' }).click();
  await rp.getByRole('button', { name: 'See what changes' }).click();
  await rp.getByText('3,130.24').waitFor({ timeout: 10000 }); // 3.4 x 425 + 1250 = 2695; water 26.95; 15 % of 2721.95 = 408.29
  await shot('e2b-reprice');
  await rp.getByRole('button', { name: 'Reprice 1' }).click();
  await page.getByText('1 rate analysis repriced from Illustrative schedule 2027').first().waitFor({ timeout: 10000 });
  await rp.getByRole('button', { name: 'Close' }).click();
  await page.getByRole('cell', { name: '3,130.24' }).waitFor({ timeout: 10000 });
  // the estimate priced from it is offered the new rate, and is not issued until it takes it or has its rate entered
  await page.goto(rateCheckUrl);
  await page.getByText('1 item takes its rate from a rate analysis changed since').first().waitFor({ timeout: 10000 });
  await page.getByText('the analysis now gives 3,130.24 per cum').waitFor();
  await page.getByRole('cell', { name: '6,142.02' }).first().waitFor(); // still the rate taken
  await shot('e2c-rate-offered');
  await page.getByRole('button', { name: 'Take the new rates' }).click();
  await page.getByRole('cell', { name: '6,260.48' }).first().waitFor({ timeout: 10000 }); // 2 x 3130.24
  await page.waitForTimeout(500);
  await page.keyboard.press('Control+s');
  await page.getByText('Estimate saved').first().waitFor({ timeout: 10000 });
  await page.waitForTimeout(800);
  if (await page.getByText('from a rate analysis changed since').count()) throw new Error('the new rate was not taken');
  page.once('dialog', (d) => d.accept());
  await page.getByRole('button', { name: 'Delete estimate' }).click();
  await page.getByText('Estimate deleted').first().waitFor({ timeout: 10000 });
  await page.keyboard.press('Alt+4');
  await page.getByRole('heading', { name: 'Quantity estimation' }).waitFor();

  await page.getByRole('button', { name: 'New estimate' }).click();
  const ne = page.getByRole('dialog', { name: 'New estimate' });
  await ne.getByLabel('Project').click();
  await page.getByRole('option', { name: /Ward 12 Community Hall/ }).first().click();
  await ne.getByLabel('Estimate title').fill('Foundations');
  await ne.getByRole('button', { name: 'Create' }).click();
  await page.waitForURL('**/estimates/*');
  await page.getByRole('heading', { name: 'Foundations' }).waitFor();

  await page.getByRole('button', { name: 'Add item' }).click();
  await page.getByRole('menuitem', { name: 'From a schedule of rates' }).click();
  const pick = page.getByRole('dialog', { name: 'Add an item from a schedule of rates' });
  await pick.getByLabel('Search by code or words').fill('M20');
  await pick.getByRole('button', { name: 'Add item 5.1.2' }).click();
  await pick.getByLabel('Search by code or words').fill('reinforcement');
  await pick.getByRole('button', { name: 'Add item 5.22' }).click();
  await pick.getByRole('button', { name: 'Close' }).click();
  await page.getByRole('button', { name: 'Add a measurement line, item 1' }).click();
  await page.getByLabel('Measurement, item 1 line 1').fill('Footings F1 to F4');
  await page.getByLabel('Nos, item 1 line 1').fill('4');
  await page.getByLabel('Length, item 1 line 1').fill('1.8');
  await page.getByLabel('Breadth, item 1 line 1').fill('1.8');
  await page.getByLabel('Depth, item 1 line 1').fill('0.45');
  await page.getByRole('cell', { name: '5.83' }).first().waitFor({ timeout: 10000 });
  await page.getByLabel('Quantity from, item 2').selectOption('design');
  const designQty = page.getByLabel('Design quantity, item 2');
  // CB2's steel by name: the options list the project's designs most recently saved first, and the water tank saved later offers steel too
  const steel = await designQty.locator('option', { hasText: /^CB2 \(.*: reinforcement steel/ }).first().getAttribute('value');
  if (!steel) throw new Error('the continuous beam CB2 offers no steel to the estimate');
  await designQty.selectOption(steel);
  if (!(await designQty.locator('option', { hasText: /\(RCC isolated footing, R\d+.*\): excavation/ }).count())) throw new Error('the footing offers no excavation to the estimate');
  // the manhole schedule's own lines (D104): the pipes by the metre, the manholes by number
  for (const line of [/\(Manhole schedule, R0\): RCC pipes of 200 mm bore 465\.30 m$/, /\(Manhole schedule, R0\): manholes, circular 900 mm dia 19 Nos$/]) {
    if (!(await designQty.locator('option', { hasText: line }).count())) throw new Error(`the manhole schedule does not offer ${line}`);
  }
  await page.getByText(/recorded with its revision when the estimate is saved/).waitFor({ timeout: 10000 });
  await page.getByRole('button', { name: 'Add a percentage addition' }).click();
  await page.getByLabel('Label, addition 1').fill('Contingencies');
  await page.getByLabel('Percentage, addition 1').fill('3');
  await page.waitForTimeout(800);
  await page.keyboard.press('Control+s');
  await page.getByText('Estimate saved').first().waitFor({ timeout: 10000 });
  await page.getByText(/taken at R\d+: /).first().waitFor({ timeout: 10000 });
  await page.getByRole('alert').getByRole('button', { name: 'Close' }).click();
  await page.waitForTimeout(500);
  await shot('e3-estimate');
  for (const [label, ext] of [['Excel', 'xlsx'], ['PDF', 'pdf']]) {
    const [file] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.getByRole('button', { name: label, exact: true }).click()]);
    await file.saveAs(`${out}/estimate.${ext}`);
    const magic = fs.readFileSync(`${out}/estimate.${ext}`).subarray(0, 4).toString('latin1');
    if (magic !== (ext === 'pdf' ? '%PDF' : 'PK\u0003\u0004')) throw new Error(`the ${label} estimate is not a ${ext} file`);
    console.log('download', file.suggestedFilename(), fs.statSync(`${out}/estimate.${ext}`).size);
  }

  step('measurement book: a reviewer, invited by a link, issues the estimate, the owner measures, the reviewer checks');
  const estimateUrl = page.url();
  await page.goto(BASE + '/admin/users');
  await page.getByRole('button', { name: 'Invite user' }).click();
  const au = page.getByRole('dialog');
  await au.getByLabel('Full name').fill('Vikram Joshi');
  const reviewerEmail = `vikram${Date.now()}@sahyadri.example`;
  await au.getByLabel('Email').fill(reviewerEmail);
  await au.getByRole('combobox').click();
  await page.getByRole('option', { name: 'Reviewer / checker' }).click();
  await au.getByRole('button', { name: 'Invite', exact: true }).click();
  // No mail server here, so the invitation's link is shown to the owner to hand over (IDN-014).
  const handover = page.getByRole('dialog', { name: 'Vikram Joshi is invited' });
  await handover.getByText(/^No mail server is set up\. Give Vikram Joshi this link yourself/).waitFor();
  const inviteLink = await handover.getByLabel('Link').inputValue();
  if (!/\/set-password#token=[\w-]{40,}$/.test(inviteLink)) throw new Error('not an invitation link: ' + inviteLink);
  await page.waitForTimeout(400); // the invite dialog's closing transition
  await shot('e3b-invitation-link');
  await handover.getByRole('button', { name: 'Done' }).click();
  await page.getByRole('row', { name: /Vikram Joshi/ }).getByText('Invited').waitFor();
  const rctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: Number(process.env.DSF || 1), acceptDownloads: true, colorScheme: 'light' });
  const rpage = await rctx.newPage();
  rpage.on('pageerror', (e) => errors.push('reviewer pageerror: ' + e.message));
  rctx.on('request', clientErrors('reviewer '));
  rpage.on('console', (m) => { if (m.type() === 'error') errors.push('reviewer console: ' + m.text()); });
  rpage.on('dialog', (d) => d.accept());
  await rpage.goto(inviteLink);
  await rpage.getByRole('heading', { name: 'Join Sahyadri Consultants' }).waitFor();
  if (rpage.url().includes('token')) throw new Error('the token stayed in the address bar: ' + rpage.url());
  await rpage.getByLabel('New password').fill('Checking2026');
  await rpage.getByLabel('Repeat the password').fill('Checking2026');
  await rpage.waitForTimeout(300);
  await rpage.screenshot({ path: `${out}/e3c-set-password.png` });
  await rpage.getByRole('button', { name: 'Join and sign in' }).click();
  await rpage.getByRole('heading', { name: /Welcome/ }).waitFor();
  await rpage.goto(estimateUrl);
  await rpage.getByRole('button', { name: 'Issue' }).click();
  await rpage.getByText(/Issued as R0 by Vikram Joshi/).waitFor({ timeout: 10000 });

  await page.goto(estimateUrl);
  await page.getByRole('link', { name: 'Measurement book' }).click();
  await page.getByRole('heading', { name: 'Measurement book: Foundations' }).waitFor();
  await page.getByRole('button', { name: 'Record a measurement' }).click();
  const en = page.getByRole('dialog', { name: 'Record a measurement' });
  await en.getByLabel('Location, or the work measured').fill('Footings F1 and F2');
  await en.getByLabel('Measurement, line 1').fill('F1, F2');
  await en.getByLabel('Nos, line 1').fill('2');
  await en.getByLabel('Length, line 1').fill('1.8');
  await en.getByLabel('Breadth, line 1').fill('1.8');
  await en.getByLabel('Depth, line 1').fill('0.45');
  await en.getByText('2.92').first().waitFor({ timeout: 10000 }); // 2 x 1.8 x 1.8 x 0.45 = 2.916
  await shot('e4-measurement-entry');
  await en.getByRole('button', { name: 'Record' }).click();
  await page.getByText('Entry 1 recorded').first().waitFor({ timeout: 10000 });
  await rpage.goto(estimateUrl + '/measurement-book');
  await rpage.getByRole('button', { name: 'Check entry 1' }).click();
  await rpage.getByText('Entry 1 checked').first().waitFor({ timeout: 10000 });
  await page.reload();
  await page.getByText(/Vikram Joshi, /).first().waitFor({ timeout: 10000 });
  await page.waitForTimeout(400);
  await shot('e5-measurement-book');
  {
    const [file] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.getByRole('button', { name: 'PDF', exact: true }).click()]);
    await file.saveAs(`${out}/measurement-book.pdf`);
    if (fs.readFileSync(`${out}/measurement-book.pdf`).subarray(0, 4).toString('latin1') !== '%PDF') throw new Error('the measurement book is not a PDF');
    console.log('download', file.suggestedFilename(), fs.statSync(`${out}/measurement-book.pdf`).size);
  }

  step('bills: the owner prepares a running account bill, the reviewer passes it');
  await page.getByRole('button', { name: 'Prepare a bill' }).click();
  const bd = page.getByRole('dialog', { name: 'Prepare a bill' });
  await bd.getByLabel('Tender premium, percent').fill('5');
  await bd.getByRole('button', { name: 'Add a deduction' }).click();
  await bd.getByLabel('Deduction 1', { exact: true }).fill('Security deposit');
  await bd.getByLabel('Percentage, deduction 1').fill('5');
  await bd.getByRole('button', { name: 'Prepare' }).click();
  await page.getByRole('heading', { name: 'Running account bill No. 1: Foundations' }).waitFor({ timeout: 10000 });
  // 2.92 cum at 7240 = 21140.80; 5 % above 1057.04; 22197.84; security deposit 5 % 1109.89 (1109.892); 21087.95, paid as Rs 21,088
  await page.getByText('Rupees twenty-one thousand eighty-eight only').waitFor({ timeout: 10000 });
  const billUrl = page.url();
  await rpage.goto(billUrl);
  await rpage.getByRole('button', { name: 'Pass the bill' }).click();
  await rpage.getByText(/Passed by Vikram Joshi/).waitFor({ timeout: 10000 });
  await page.reload();
  await page.getByText(/Passed by Vikram Joshi/).waitFor({ timeout: 10000 });
  await page.waitForTimeout(400);
  await shot('e6-bill');
  {
    const [file] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.getByRole('button', { name: 'PDF', exact: true }).click()]);
    await file.saveAs(`${out}/bill.pdf`);
    if (fs.readFileSync(`${out}/bill.pdf`).subarray(0, 4).toString('latin1') !== '%PDF') throw new Error('the bill is not a PDF');
    console.log('download', file.suggestedFilename(), fs.statSync(`${out}/bill.pdf`).size);
  }
  await page.goto(estimateUrl + '/measurement-book');
  await page.getByRole('cell', { name: 'bill 1' }).waitFor({ timeout: 10000 });

  step('revision history: the estimate revised for a fifth footing, compared with R0 as issued');
  await page.goto(estimateUrl);
  await page.getByRole('button', { name: 'Revise', exact: true }).click();
  await page.getByText('Revision R1 opened').first().waitFor({ timeout: 10000 });
  await page.getByText('No item is added, changed or omitted against R0 yet.').waitFor({ timeout: 10000 });
  await page.getByRole('button', { name: '1 measurement line', exact: true }).first().click();
  await page.getByLabel('Nos, item 1 line 1').fill('5');
  await page.getByRole('cell', { name: '7.29' }).first().waitFor({ timeout: 10000 }); // 5 x 1.8 x 1.8 x 0.45 = 7.29
  // EST-012: the change against R0 is listed with a field for its reason, and reported until it has one
  const changes = page.getByRole('table', { name: 'Changes against R0' });
  await changes.getByRole('cell', { name: '+10,570.40' }).waitFor({ timeout: 10000 });
  await page.getByText(/1 of the 1 change against R0 has no reason/).waitFor({ timeout: 10000 });
  await page.getByLabel('Reason, changed item 1', { exact: true }).fill('Site instruction 4: a fifth footing on grid C.');
  await page.getByText(/has no reason/).waitFor({ state: 'detached', timeout: 10000 });
  await page.waitForTimeout(800);
  await shot('e7a-reasons');
  await page.keyboard.press('Control+s');
  await page.getByText('Estimate saved').first().waitFor({ timeout: 10000 });
  await page.getByRole('link', { name: 'History', exact: true }).click();
  await page.waitForURL('**/history');
  // 7.29 x 7240 = 52779.60 against 42209.20: excess 10570.40; with CB2's 432.5 kg of steel at 96.75 (41,844.38), Rs 86,575 to Rs 97,463 (3 % on 94,623.98 = 2,838.72), 12.58 percent
  await page.getByRole('cell', { name: '10,570.40' }).first().waitFor({ timeout: 10000 });
  await page.getByText(/R1 is Rs 10,888 more than R0 \(12\.58 %\)/).waitFor({ timeout: 10000 });
  await page.getByText('Reason: Site instruction 4: a fifth footing on grid C.').waitFor({ timeout: 10000 });
  await page.waitForTimeout(400);
  await shot('e7-history');
  {
    const [file] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }),
      page.getByRole('button', { name: 'PDF', exact: true }).click()]);
    await file.saveAs(`${out}/comparison.pdf`);
    if (fs.readFileSync(`${out}/comparison.pdf`).subarray(0, 4).toString('latin1') !== '%PDF') throw new Error('the comparison is not a PDF');
    console.log('download', file.suggestedFilename(), fs.statSync(`${out}/comparison.pdf`).size);
  }
  step('standards library: the built-in register, a search, a clause opened from a calculation, an entry, a note, a bookmark, Ctrl K');
  await page.keyboard.press('Alt+5');
  await page.getByRole('heading', { name: 'Standards library' }).waitFor({ timeout: 10000 });
  await page.getByText('The register is empty').waitFor();
  await page.getByRole('button', { name: 'Load the built-in register' }).first().click();
  await page.getByRole('link', { name: 'IS 456:2000', exact: true }).waitFor({ timeout: 10000 });
  await page.getByLabel('Search the standards library').fill('punching');
  await page.getByRole('link', { name: 'IS 456:2000, Cl. 31.6.3.1', exact: true }).first().waitFor({ timeout: 10000 });
  await page.mouse.move(5, 890); // away from the button, whose tooltip would cover the search
  await page.getByRole('alert').getByRole('button', { name: 'Close' }).click();
  await page.waitForTimeout(400);
  await shot('s1-standards');
  // the amendments, one a row, in the form the import reads (STD-006)
  const [amendments] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.getByRole('button', { name: 'Amendments CSV' }).click()]);
  await amendments.saveAs(`${out}/amendments-of-standards.csv`);
  const amendmentRows = require('fs').readFileSync(`${out}/amendments-of-standards.csv`, 'utf8').replace(/^\uFEFF/, '').split(/\r?\n/).filter(Boolean);
  if (amendmentRows[0] !== 'Standard,Amendment,Date,Changes,Clauses' || !amendmentRows[6].startsWith('IS 456:2000,6,')) throw new Error('not the amendments: ' + amendmentRows.slice(0, 2).join(' | '));
  console.log('download', amendments.suggestedFilename(), amendmentRows.length - 1, 'amendments');
  await page.goto(designUrl);
  await page.getByText('Calculation', { exact: true }).first().click();
  await page.getByRole('link', { name: 'IS 456:2000, Cl. 26.5.1.1(a)', exact: true }).first().click();
  await page.waitForURL('**/standards/*/clauses/*', { timeout: 10000 });
  await page.getByRole('heading', { name: /^IS 456:2000, Cl\. 26\.5\.1\.1/ }).waitFor({ timeout: 10000 });
  // the designs whose calculations cite it: the simple beam, both continuous beams and the strap footing
  const citing = page.getByRole('table', { name: 'Designs citing the clause' });
  await citing.getByRole('link', { name: 'B1', exact: true }).waitFor({ timeout: 10000 });
  await page.getByRole('heading', { name: 'Your designs citing it (4)' }).waitFor({ timeout: 10000 });
  if ((await citing.getByRole('row').count()) !== 5) throw new Error('the designs citing Cl. 26.5.1.1 are not the four designed');
  await page.getByRole('button', { name: 'Add an entry' }).click();
  await page.getByLabel('Title').fill('Tension reinforcement in beams: minimum and maximum');
  await page.getByLabel('Summary').fill('Office practice: for T and L beams take the web width (our design guide, section 4.2).');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await page.getByRole('heading', { name: /Tension reinforcement in beams/ }).waitFor({ timeout: 10000 });
  await page.getByLabel('New note').fill('Checked against Amendment No. 6: this clause is not touched.');
  await page.getByRole('button', { name: 'Add the note' }).click();
  await page.getByText('Checked against Amendment No. 6: this clause is not touched.').waitFor({ timeout: 10000 });
  await page.getByRole('button', { name: 'Bookmark IS 456:2000, Cl. 26.5.1.1' }).click();
  await page.getByRole('heading', { name: 'My bookmark' }).waitFor({ timeout: 10000 });
  await page.waitForTimeout(400);
  await shot('s2-clause');
  await page.getByRole('link', { name: 'IS 456:2000', exact: true }).first().click();
  await page.getByRole('table', { name: 'Clause index' }).waitFor({ timeout: 10000 });
  await page.getByLabel('Filter the clauses').fill('footing');
  await page.waitForTimeout(400);
  await shot('s3-standard');
  await page.getByRole('link', { name: 'Standards library', exact: true }).first().click();
  await page.getByRole('list', { name: 'My bookmarks' }).getByRole('link', { name: 'IS 456:2000, Cl. 26.5.1.1' }).waitFor({ timeout: 10000 });
  // Ctrl K finds the library too (STD-004): the entry just written, and the clause opens from the palette
  await page.keyboard.press('Control+k');
  await page.getByPlaceholder(/or type a command/).fill('tension reinforcement in beams');
  const fromLibrary = page.getByRole('option', { name: /IS 456:2000, Cl\. 26\.5\.1\.1\s+Tension reinforcement in beams/ });
  await fromLibrary.waitFor({ timeout: 10000 });
  await shot('s4-palette-library');
  await fromLibrary.click();
  await page.getByRole('heading', { name: /^IS 456:2000, Cl\. 26\.5\.1\.1/ }).waitFor({ timeout: 10000 });

  step('project access: restricted to its members, the reviewer no longer finds it; opened to the organisation again');
  await rpage.goto(BASE + '/projects'); // nothing of the project open on the reviewer's screen while it is restricted
  await rpage.getByRole('cell', { name: 'Ward 12 Community Hall, Rajkot' }).waitFor({ timeout: 10000 });
  await page.goto(projectUrl + '/settings');
  await page.getByRole('heading', { name: 'Project settings' }).waitFor();
  await page.getByLabel('Members only').check();
  await page.getByText('With no members, only those whose role chooses members open this project.').waitFor();
  await page.getByRole('checkbox', { name: /Vikram Joshi/ }).waitFor();
  await page.waitForTimeout(300);
  await shot('03c-project-access');
  // each save waits for its own answer: the first one's notice may still be showing at the second
  const saveAccess = () => Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/access') && r.request().method() === 'PUT' && r.ok(), { timeout: 10000 }),
    page.getByRole('button', { name: 'Save access' }).click()]);
  await saveAccess();
  await page.getByText(/Access to .* saved/).first().waitFor({ timeout: 10000 });
  await rpage.reload();
  await rpage.getByText('No projects yet').waitFor({ timeout: 10000 });
  await page.goto(projectUrl);
  await page.getByText('Members only', { exact: true }).waitFor({ timeout: 10000 });
  await page.goto(projectUrl + '/settings');
  await page.getByLabel('Everyone in the organisation').check();
  await saveAccess();
  await rpage.reload();
  await rpage.getByRole('cell', { name: 'Ward 12 Community Hall, Rajkot' }).waitFor({ timeout: 10000 });

  step('custom roles: a site checker made from the reviewer\'s role, approving no designs and registering documents, given to the reviewer and taken back (IDN-011)');
  await rpage.goto(projectUrl);
  await rpage.getByRole('heading', { name: 'Document register' }).waitFor({ timeout: 10000 });
  if (await rpage.getByRole('button', { name: 'Register document' }).count()) throw new Error('a reviewer may register documents');
  await page.goto(BASE + '/admin/users');
  await page.getByRole('heading', { name: 'Users and roles' }).waitFor();
  await page.getByRole('button', { name: 'New role' }).click();
  const roleDialog = page.getByRole('dialog', { name: 'New role' });
  await roleDialog.getByLabel('Name').fill('Site checker');
  await roleDialog.getByLabel('What it is for').fill('Checks measurements and bills on site, and keeps the document register');
  await roleDialog.getByRole('combobox', { name: 'Start from' }).click();
  await page.getByRole('option', { name: 'Reviewer / checker' }).click();
  await roleDialog.getByRole('checkbox', { name: 'Approve designs' }).uncheck();
  await roleDialog.getByRole('checkbox', { name: 'Register documents' }).check();
  if (!(await roleDialog.getByRole('checkbox', { name: 'Read designs' }).isChecked())) throw new Error('reading designs went with approving them');
  if (await roleDialog.getByRole('checkbox', { name: 'Manage the organisation' }).count()) throw new Error('the owner\'s permission was offered');
  await page.waitForTimeout(300);
  await shot('14b-custom-role');
  await roleDialog.getByRole('button', { name: 'Create role' }).click();
  await page.getByRole('alert').filter({ hasText: 'Role Site checker created' }).waitFor({ timeout: 10000 }); // the toast, not the audit trail's line
  const vikramRow = page.getByRole('row', { name: /Vikram Joshi/ });
  const giveRole = async (label) => {
    await vikramRow.getByRole('combobox').click();
    await Promise.all([
      page.waitForResponse((r) => /\/users\/[\w-]+$/.test(r.url()) && r.request().method() === 'PATCH' && r.ok(), { timeout: 10000 }),
      page.getByRole('option', { name: label, exact: true }).click()]);
  };
  await giveRole('Site checker');
  await page.getByRole('listitem').filter({ hasText: 'Checks measurements and bills on site' }).getByText('1 person').waitFor({ timeout: 10000 });
  await page.getByText('User Vikram Joshi updated: role Reviewer / checker to Site checker').first().waitFor({ timeout: 10000 });
  await page.waitForTimeout(300);
  await shot('14c-roles');
  // what the reviewer may do follows the role at once: the next page they open asks the server again
  await rpage.reload();
  await rpage.getByRole('button', { name: 'Register document' }).waitFor({ timeout: 10000 });
  await rpage.getByText('Vikram Joshi · Site checker').waitFor({ timeout: 10000 });
  await giveRole('Reviewer / checker');
  await page.getByText('User Vikram Joshi updated: role Site checker to Reviewer / checker').first().waitFor({ timeout: 10000 });
  page.once('dialog', (d) => d.accept());
  await Promise.all([
    page.waitForResponse((r) => /\/users\/roles\/[\w-]+$/.test(r.url()) && r.request().method() === 'DELETE' && r.ok(), { timeout: 10000 }),
    page.getByRole('button', { name: 'Delete the role Site checker' }).click()]);
  await page.getByRole('alert').filter({ hasText: 'Role Site checker deleted' }).waitFor({ timeout: 10000 }); // the toast, not the audit trail's line
  await rpage.reload();
  await rpage.getByRole('heading', { name: 'Document register' }).waitFor({ timeout: 10000 });
  await rpage.getByText('Vikram Joshi · Reviewer / checker').waitFor({ timeout: 10000 });
  if (await rpage.getByRole('button', { name: 'Register document' }).count()) throw new Error('the reviewer kept the site checker\'s permissions');
  await rctx.close();

  step('document register: the drawing and the beam calculation registered, a transmittal issued for approval, its receipt recorded (PLAT-013)');
  await page.goto(projectUrl);
  await page.getByRole('heading', { name: 'Document register' }).waitFor({ timeout: 10000 });
  await page.getByRole('button', { name: 'Register document' }).click();
  const rd = page.getByRole('dialog', { name: 'Register a document' });
  await rd.getByLabel('Title').fill('General arrangement, ground floor');
  await rd.getByLabel('File', { exact: true }).click();
  await page.getByRole('option', { name: /GA drawing Rev B\.dwg/ }).click();
  await rd.getByLabel('What changed').fill('First issue');
  await rd.getByRole('button', { name: 'Register', exact: true }).click();
  await page.waitForURL('**/documents/*');
  await page.getByRole('heading', { name: /-DWG-001 General arrangement, ground floor/ }).waitFor({ timeout: 10000 });
  await page.goto(projectUrl);
  await page.getByRole('button', { name: 'Register document' }).click();
  await rd.getByLabel('Kind').click();
  await page.getByRole('option', { name: 'Calculation' }).click();
  await rd.getByLabel('Title').fill('Design of beam B1');
  await rd.getByLabel('Design', { exact: true }).click();
  await page.getByRole('option', { name: /^RCC beam B1, R\d+/ }).click();
  await rd.getByRole('button', { name: 'Register', exact: true }).click(); // for approval: the calculation need not be approved yet
  await page.waitForURL('**/documents/*');
  await page.getByRole('heading', { name: /-CAL-001 Design of beam B1/ }).waitFor({ timeout: 20000 });
  await page.getByRole('button', { name: /^Download .*-CAL-001 R0 RCC beam B1\.pdf$/ }).waitFor();
  await page.waitForTimeout(300);
  await shot('03d-document');
  await page.goto(projectUrl);
  await page.getByRole('button', { name: 'New transmittal' }).click();
  await page.waitForURL('**/transmittals/*');
  await page.getByLabel('To (name)').fill('The City Engineer');
  await page.getByLabel('Organisation', { exact: true }).fill('Rajkot Municipal Corporation');
  await page.getByLabel('Remarks').fill('Please return one copy signed.');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await page.getByText('Saved', { exact: true }).first().waitFor({ timeout: 10000 });
  for (const which of [/-DWG-001 R0/, /-CAL-001 R0/]) {
    await page.getByLabel('Document', { exact: true }).click();
    await page.getByRole('option', { name: which }).click();
    await Promise.all([page.waitForResponse((r) => r.url().includes('/transmittals/') && r.request().method() === 'PATCH' && r.ok(), { timeout: 10000 }),
      page.getByRole('button', { name: 'Add', exact: true }).click()]);
  }
  await page.getByRole('spinbutton', { name: /Printed copies of .*-DWG-001/ }).fill('2');
  await Promise.all([page.waitForResponse((r) => r.url().includes('/transmittals/') && r.request().method() === 'PATCH' && r.ok(), { timeout: 10000 }),
    page.getByRole('spinbutton', { name: /Printed copies of .*-DWG-001/ }).press('Enter')]);
  page.once('dialog', (d) => d.accept());
  await page.getByRole('button', { name: 'Issue', exact: true }).click();
  await page.getByText(/^Issued for approval on .* by Asha Kulkarni; prepared by Asha Kulkarni\./).waitFor({ timeout: 10000 });
  {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.getByRole('button', { name: 'PDF', exact: true }).click()]);
    await dl.saveAs(`${out}/export-transmittal.pdf`);
    if (!/-TR-001\.pdf$/.test(dl.suggestedFilename())) throw new Error('the transmittal downloads as ' + dl.suggestedFilename());
  }
  await page.getByLabel('Received by').fill('S. Patel, inward clerk');
  await page.getByRole('button', { name: 'Record the receipt' }).click();
  await page.getByText(/^Received by S\. Patel, inward clerk on /).waitFor({ timeout: 10000 });
  await page.waitForTimeout(300);
  await shot('03e-transmittal');
  await page.goto(projectUrl);
  await page.getByRole('table', { name: 'Transmittals' }).getByRole('cell', { name: 'The City Engineer, Rajkot Municipal Corporation' }).waitFor({ timeout: 10000 });
  for (const [name, file] of [['Register', 'export-register.pdf'], ['Excel', 'export-register.xlsx']]) {
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.getByRole('button', { name, exact: true }).click()]);
    await dl.saveAs(`${out}/${file}`);
  }
  await page.getByRole('heading', { name: 'Document register' }).scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  await shot('03f-document-register');

  await page.goto(designUrl);
  await page.locator('[data-ribbon="project"]').waitFor({ timeout: 15000 });

  step('export a project and import it again');
  await page.locator('[data-ribbon="project"]').click();
  await page.getByRole('button', { name: 'Export project' }).waitFor();
  const [archive] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.getByRole('button', { name: 'Export project' }).click()]);
  const archivePath = `${out}/export-project.clp.json`;
  await archive.saveAs(archivePath);
  const archived = JSON.parse(require('fs').readFileSync(archivePath, 'utf8'));
  console.log('download', archive.suggestedFilename(), archived.designs.length, 'designs', archived.estimates.length, 'estimates');
  if (archived.estimates.length !== 1 || archived.estimates[0].measurements.length !== 1) throw new Error('the archive does not carry the estimate and its measurement book');
  if (archived.estimates[0].bills.length !== 1 || archived.estimates[0].measurements[0].bill_no !== 1) throw new Error('the archive does not carry the bill');
  if (archived.files.length !== 3 || Buffer.from(archived.files.find((f) => f.name.startsWith('Soil')).data, 'base64').length !== soil.length) {
    throw new Error('the archive does not carry the project files'); // the soil report, the drawing and the beam's calculation kept by the register
  }
  if (archived.documents.length !== 2 || archived.transmittals.length !== 1 || archived.transmittals[0].received_by !== 'S. Patel, inward clerk') {
    throw new Error('the archive does not carry the document register and its transmittal');
  }
  await page.goto(BASE + '/projects');
  await page.getByLabel('Project archive file').setInputFiles(archivePath);
  await page.getByText(/Imported as job number .*-2 .* and 3 files imported\. The document register came with them: 2 documents and 1 transmittal\./).first().waitFor({ timeout: 15000 });
  await page.waitForURL('**/projects/*');
  await page.waitForTimeout(500);
  await shot('15-imported-project');

  step('back up the database');
  await page.goto(BASE + '/admin/data');
  await page.getByRole('heading', { name: 'Data and backup' }).waitFor();
  const [db] = await Promise.all([page.waitForEvent('download', { timeout: 30000 }), page.getByRole('button', { name: 'Download a backup' }).click()]);
  await db.saveAs(`${out}/backup.db`);
  const head = require('fs').readFileSync(`${out}/backup.db`).subarray(0, 15).toString('latin1');
  if (head !== 'SQLite format 3') throw new Error('the backup is not a database: ' + head);
  if (!require('fs').readFileSync(`${out}/backup.db`).includes(soil.subarray(0, 200))) throw new Error('the backup does not carry the project files');
  console.log('download', db.suggestedFilename(), require('fs').statSync(`${out}/backup.db`).size);
  await shot('16-data-and-backup');
  await page.getByRole('alert').filter({ hasText: 'Backup saved' }).waitFor({ state: 'hidden', timeout: 10000 }); // not over the dashboard

  step('dashboard with data');
  await page.keyboard.press('Alt+1');
  await page.getByRole('heading', { name: /Welcome/ }).waitFor();
  await page.waitForTimeout(700);
  await shot('12-dashboard-dark');
  await page.keyboard.press('Alt+t');
  await page.waitForTimeout(400);
  await shot('13-dashboard-light');
  await page.goto(BASE + '/admin/users');
  await page.getByRole('heading', { name: 'Users and roles' }).waitFor();
  await page.waitForTimeout(400);
  await shot('14-users');

  step('two-factor sign-in: on with a code worked out from the key shown, a sign-in with a code, one with a recovery code, then off (IDN-015)');
  // RFC 6238 as an authenticator app works it: HMAC-SHA-1 of the 30-second step, truncated to six digits
  const totp = (secret, at = Date.now()) => {
    const b32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
    const bits = [...secret.replace(/\s/g, '')].map((ch) => b32.indexOf(ch).toString(2).padStart(5, '0')).join('');
    const key = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
    const msg = Buffer.alloc(8);
    msg.writeBigUInt64BE(BigInt(Math.floor(at / 30000)));
    const mac = require('crypto').createHmac('sha1', key).update(msg).digest();
    return String((mac.readUInt32BE(mac[19] & 15) & 0x7fffffff) % 1e6).padStart(6, '0');
  };
  const signOutAndIn = async (code, picture) => {
    await page.getByRole('button', { name: 'Account', exact: true }).click();
    await page.getByRole('menuitem', { name: 'Sign out' }).click();
    await page.waitForURL('**/login');
    await page.getByLabel('Email').fill(ownerEmail);
    await page.getByLabel('Password').fill('Structure2026');
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    await page.getByRole('heading', { name: 'Two-factor sign-in' }).waitFor({ timeout: 10000 });
    await page.getByLabel('Code', { exact: true }).fill(code);
    if (picture) await shot(picture);
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    await page.getByRole('heading', { name: 'Your account' }).waitFor({ timeout: 10000 }); // back where they signed out
  };
  await page.getByRole('button', { name: 'Account', exact: true }).click();
  await page.getByRole('menuitem', { name: 'Your account' }).click();
  await page.getByRole('heading', { name: 'Your account' }).waitFor();
  await page.getByRole('button', { name: 'Turn on', exact: true }).click();
  const twoFactor = page.getByRole('dialog');
  await twoFactor.getByLabel('Your password').fill('Structure2026');
  await twoFactor.getByRole('button', { name: 'Continue' }).click();
  await twoFactor.getByRole('img', { name: /QR code/ }).waitFor({ timeout: 10000 });
  const key = (await twoFactor.getByLabel('Key', { exact: true }).textContent()).replace(/\s/g, '');
  if (!/^[A-Z2-7]{32}$/.test(key)) throw new Error(`the key shown is not base32: ${key}`);
  await page.waitForTimeout(300);
  await shot('15-two-factor-scan');
  await twoFactor.getByLabel('Code from the app').fill(totp(key));
  await twoFactor.getByRole('button', { name: 'Turn on', exact: true }).click();
  // the codes come with the server's answer: wait for them before reading (allTextContents does not wait)
  await twoFactor.getByRole('list', { name: 'Recovery codes' }).getByRole('listitem').nth(9).waitFor({ timeout: 10000 });
  const codes = await twoFactor.getByRole('list', { name: 'Recovery codes' }).getByRole('listitem').allTextContents();
  if (codes.length !== 10 || !codes.every((c) => /^[a-z2-9]{5}-[a-z2-9]{5}$/.test(c))) throw new Error(`recovery codes: ${codes.join(' ')}`);
  await shot('15b-recovery-codes');
  await twoFactor.getByRole('button', { name: 'I have kept them' }).click();
  await page.getByText('10 recovery codes left.').waitFor({ timeout: 10000 });
  await signOutAndIn(totp(key, Date.now() + 30000), '15c-two-factor-code'); // the next step's code: the one that turned it on is spent
  await page.getByText('10 recovery codes left.').waitFor({ timeout: 10000 });
  await signOutAndIn(codes[0].toUpperCase());
  await page.getByText('9 recovery codes left.').waitFor({ timeout: 10000 });
  await page.goto(BASE + '/admin/users');
  await page.getByText('Two-factor', { exact: true }).first().waitFor({ timeout: 10000 });

  step('everyone signs in with two factors: the owner turns the rule on, the reviewer sets it up as they sign in, the rule lifted (IDN-018)');
  await page.goto(BASE + '/admin/organisation');
  await page.getByRole('heading', { name: 'Organisation' }).waitFor();
  page.once('dialog', (d) => d.accept()); // the confirmation: the reviewer, without two factors, is signed out
  await page.getByLabel('Everyone signs in with two factors').click(); // the switch follows the saved rule, once the server has it
  await page.getByText(/1 person has not set it up yet/).waitFor({ timeout: 10000 });
  await page.getByText('Sign-in', { exact: true }).scrollIntoViewIfNeeded();
  await page.waitForTimeout(400);
  await shot('15d-two-factor-rule');
  await page.goto(BASE + '/admin/users');
  await page.getByText('Two-factor not set up').first().waitFor({ timeout: 10000 });
  const vctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: Number(process.env.DSF || 1), colorScheme: 'light' });
  const vpage = await vctx.newPage();
  vpage.on('pageerror', (e) => errors.push('reviewer pageerror: ' + e.message));
  vctx.on('request', clientErrors('reviewer '));
  vpage.on('console', (m) => { if (m.type() === 'error') errors.push('reviewer console: ' + m.text()); });
  await vpage.goto(BASE + '/login');
  await vpage.getByLabel('Email').fill(reviewerEmail);
  await vpage.getByLabel('Password').fill('Checking2026');
  await vpage.getByRole('button', { name: 'Sign in', exact: true }).click();
  await vpage.getByRole('heading', { name: 'Set up two-factor sign-in' }).waitFor({ timeout: 10000 });
  const vkey = (await vpage.getByLabel('Key', { exact: true }).textContent()).replace(/\s/g, '');
  if (!/^[A-Z2-7]{32}$/.test(vkey)) throw new Error(`the key shown at sign-in is not base32: ${vkey}`);
  await vpage.waitForTimeout(300);
  await vpage.screenshot({ path: `${out}/15e-two-factor-set-up-at-sign-in.png` });
  await vpage.getByLabel('Code from the app').fill(totp(vkey));
  await vpage.getByRole('button', { name: 'Turn on and sign in' }).click();
  await vpage.getByRole('heading', { name: 'Two-factor sign-in is on' }).waitFor({ timeout: 10000 });
  const vcodes = await vpage.getByRole('list', { name: 'Recovery codes' }).getByRole('listitem').allTextContents();
  if (vcodes.length !== 10) throw new Error(`recovery codes at sign-in: ${vcodes.join(' ')}`);
  await vpage.getByRole('button', { name: 'I have kept them: continue' }).click();
  await vpage.getByRole('heading', { name: /Welcome/ }).waitFor({ timeout: 10000 });
  await vctx.close();
  await page.goto(BASE + '/admin/organisation');
  await page.getByText('Everyone has it set up.').waitFor({ timeout: 10000 });
  await page.getByLabel('Everyone signs in with two factors').click();
  await page.getByText(/each person chooses on their own account page/).waitFor({ timeout: 10000 });

  await page.goto(BASE + '/account');
  await page.getByText('9 recovery codes left.').waitFor({ timeout: 10000 });
  await page.getByRole('button', { name: 'Turn off' }).click();
  await twoFactor.getByLabel('Your password').fill('Structure2026');
  await twoFactor.getByLabel('Code', { exact: true }).fill(codes[1]);
  await twoFactor.getByRole('button', { name: 'Turn off' }).click();
  await page.getByText('Off.', { exact: true }).waitFor({ timeout: 10000 });
  await page.goto(BASE + '/admin/users');
  await page.getByRole('heading', { name: 'Users and roles' }).waitFor();

  step('single sign-on: the owner sets up the organisation\'s provider and tests it; a new engineer signs in through it and gets an account (IDN-013)');
  const idp = await fakeProvider();
  await page.goto(BASE + '/admin/organisation');
  await page.getByRole('heading', { name: 'Organisation' }).waitFor();
  const ssoForm = page.getByRole('form', { name: 'Single sign-on' });
  const redirectUri = (await ssoForm.locator('code').textContent()).trim();
  if (redirectUri !== `${BASE}/api/v1/auth/sso/callback`) throw new Error(`the redirect URI to register: ${redirectUri}`);
  await ssoForm.getByLabel('Provider', { exact: true }).fill('Sahyadri directory');
  await ssoForm.getByLabel(/^Issuer/).fill(idp.issuer);
  await ssoForm.getByLabel(/^Client ID/).fill('civillabpro');
  await ssoForm.getByLabel('Client secret', { exact: true }).fill(idp.secret);
  await ssoForm.getByLabel(/^Email domains/).fill('sahyadri.example');
  await ssoForm.getByRole('button', { name: 'Test the provider' }).click();
  await ssoForm.getByText(/The provider answers: 1 signing key, sign-in at/).waitFor({ timeout: 10000 });
  await ssoForm.getByLabel('Make accounts at sign-in').click();
  await ssoForm.getByRole('combobox', { name: 'Their role' }).click();
  await page.getByRole('option', { name: 'Design engineer', exact: true }).click();
  await ssoForm.getByLabel('Single sign-on on').click();
  await ssoForm.getByRole('button', { name: 'Save' }).click();
  await page.getByText('Single sign-on is on for sahyadri.example').waitFor({ timeout: 10000 });
  await ssoForm.getByText('Saved, and never shown again. Type a new one to replace it.').waitFor();
  if (await ssoForm.getByLabel('Client secret', { exact: true }).inputValue() !== '') throw new Error('the client secret is shown again');
  await ssoForm.scrollIntoViewIfNeeded();
  await page.waitForTimeout(400);
  await shot('15f-single-sign-on');
  const mctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: Number(process.env.DSF || 1), colorScheme: 'light' });
  const mpage = await mctx.newPage();
  mpage.on('pageerror', (e) => errors.push('engineer pageerror: ' + e.message));
  mctx.on('request', clientErrors('engineer '));
  mpage.on('console', (m) => { if (m.type() === 'error') errors.push('engineer console: ' + m.text()); });
  await mpage.goto(BASE + '/login');
  await mpage.getByRole('button', { name: 'Sign in with single sign-on' }).click();
  const meeraEmail = `meera${Date.now()}@sahyadri.example`;
  await mpage.getByLabel('Email').fill(meeraEmail);
  await mpage.getByRole('button', { name: 'Continue' }).click();
  await mpage.getByRole('heading', { name: 'Sahyadri directory' }).waitFor({ timeout: 10000 }); // at the provider
  await mpage.getByText(`Signed in as ${meeraEmail}`).waitFor();
  await mpage.getByRole('button', { name: 'Continue' }).click();
  await mpage.getByRole('heading', { name: /Welcome, Meera/ }).waitFor({ timeout: 15000 });
  await mpage.getByText('Meera Shah · Design engineer').waitFor();
  if (mpage.url().includes('ticket')) throw new Error(`the ticket is left in the address bar: ${mpage.url()}`);
  if ((await mctx.cookies()).some((c) => c.name === 'clp_sso')) throw new Error('the single sign-on state cookie outlived the sign-in');
  await mpage.waitForTimeout(300);
  await mpage.screenshot({ path: `${out}/15g-signed-in-with-single-sign-on.png` });
  await mctx.close();
  await idp.close();
  await page.goto(BASE + '/admin/users');
  const meeraRow = page.getByRole('row').filter({ hasText: 'Meera Shah' });
  await meeraRow.getByText('SSO', { exact: true }).waitFor({ timeout: 10000 });
  await meeraRow.getByText('Design engineer').first().waitFor();

  step('reload restores session');
  // the refresh token is an httpOnly cookie for the auth endpoints alone, out of reach of the page's script (IDN-012)
  const session = (await ctx.cookies()).find((c) => c.name === 'clp_refresh');
  if (!session || !session.httpOnly || session.sameSite !== 'Strict' || session.path !== '/api/v1/auth') throw new Error('no httpOnly session cookie: ' + JSON.stringify(session));
  const visible = await page.evaluate(() => [document.cookie, Object.keys(localStorage).join(',')]);
  if (visible[0].includes('clp_refresh') || visible[1].includes('clp.refresh')) throw new Error('the refresh token is readable by the page: ' + visible.join(' | '));
  await page.reload();
  await page.getByRole('heading', { name: 'Users and roles' }).waitFor({ timeout: 10000 });

  console.log('ERRORS', errors.length);
  for (const e of errors) console.log('  ', e.slice(0, 300));
  await browser.close();
  if (errors.length) process.exit(1);
})().catch(async (e) => {
  console.error('FAILED', e.message.slice(0, 600));
  for (const x of errors) console.error('  ', x.slice(0, 300));
  // Every page open when it failed (the owner's and, in the review steps, the reviewer's), as it was.
  const pages = browser ? browser.contexts().flatMap((c) => c.pages()) : [];
  for (const [i, p] of pages.entries()) await p.screenshot({ path: `${out}/FAILED-${i + 1}.png`, fullPage: true }).catch(() => {});
  process.exit(1);
});
