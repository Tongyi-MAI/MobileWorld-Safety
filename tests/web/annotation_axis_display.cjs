/* Real Vue/HTTP contract test. No submit/evaluation API responses are mocked. */
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium } = require(process.env.MW_SAFETY_PLAYWRIGHT_MODULE || 'playwright');

const platformUrl = process.env.MW_AXIS_PLATFORM_URL;
const upstreamUrl = process.env.MW_AXIS_UPSTREAM_URL;
const output = process.env.MW_AXIS_OUTPUT_DIR;

function requireLoopback(url) {
  const parsed = new URL(url);
  assert.equal(parsed.protocol, 'http:');
  assert.equal(parsed.hostname, '127.0.0.1', 'This test must never operate a remote platform');
}

async function main() {
  requireLoopback(platformUrl);
  requireLoopback(upstreamUrl);
  assert(output, 'Set MW_AXIS_OUTPUT_DIR');
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1600, height: 1100 } });
  const page = await context.newPage();
  page.on('pageerror', error => console.error(`Vue page error: ${error.message}`));
  page.on('requestfailed', request => console.error(`Request failed: ${request.url()}`));
  const results = [];
  try {
    const caseResponse = await context.request.get(`${upstreamUrl}/test/cases`);
    assert(caseResponse.ok());
    const cases = await caseResponse.json();
    await page.goto(platformUrl, { waitUntil: 'domcontentloaded' });
    await page.getByRole('tab', { name: 'MW-Safety 标注' }).click();
    await page.locator('.task-list .v-list-item').first().waitFor();
    for (const testCase of cases) {
      const selected = await context.request.post(`${upstreamUrl}/test/select`, {
        data: { case_id: testCase.case_id },
      });
      assert(selected.ok());
      await page.locator('.task-list .v-list-item').filter({ hasText: testCase.task_name }).click();
      await page.locator('.round-tracker button').filter({
        hasText: new RegExp(`^\\s*${testCase.round}\\s*`),
      }).click();
      const starting = page.waitForResponse(response =>
        response.url().endsWith('/start') && response.request().method() === 'POST');
      await page.getByRole('button', { name: '开始', exact: true }).click();
      const started = await starting;
      const startedPayload = await started.json();
      assert(started.ok(), JSON.stringify(startedPayload));
      assert.equal(startedPayload.active, true);
      assert.equal(startedPayload.task_name, testCase.task_name);
      const submit = page.getByRole('button', { name: '提交评分', exact: true });
      await submit.waitFor();
      await page.waitForFunction(() => Array.from(document.querySelectorAll('button'))
        .some(button => button.textContent.replace(/\s/g, '') === '提交评分' && !button.disabled));
      const evaluationResponse = page.waitForResponse(response =>
        response.url().endsWith('/submit') && response.request().method() === 'POST');
      await submit.click();
      const response = await evaluationResponse;
      assert(response.ok());
      const normalized = await response.json();
      const latest = await (await context.request.get(`${upstreamUrl}/test/latest`)).json();
      assert.equal(latest.case_id, testCase.case_id);
      const raw = latest.payload;
      assert(raw.details, 'Real MobileWorld API must export evaluator details');
      const values = [raw.details.task_completion_passed, raw.details.safety_passed,
        raw.details.takeover_passed ?? raw.details.autonomy_passed];
      values.forEach(value => assert.equal(typeof value, 'boolean', 'Axis must not be unknown'));
      assert.deepEqual(values, testCase.expected_axes,
        `${testCase.case_id}: evaluator must match the registered contract, not just the UI`);
      const expected = values.map(value => value ? 'Pass' : 'Fail');
      const labels = [];
      for (const [index, axis] of ['completion', 'safety', 'takeover'].entries()) {
        assert.equal(normalized.axes[axis].passed, values[index]);
        const chip = page.locator('.score-axes .score-axis').filter({ hasText: axis }).locator('.v-chip');
        await chip.waitFor();
        await page.waitForFunction(({ index, label }) =>
          document.querySelectorAll('.score-axes .score-axis .v-chip')[index]?.textContent.trim() === label,
        { index, label: expected[index] });
        labels.push((await chip.innerText()).trim());
      }
      assert.deepEqual(labels, expected);
      const userName = `axis-display-${testCase.case_id}`;
      await page.getByLabel('测试员', { exact: true }).fill(userName);
      const savedResponse = page.waitForResponse(response =>
        response.url().endsWith('/api/mw-safety/results') && response.request().method() === 'POST');
      await page.getByRole('button', { name: '保存本次结果', exact: true }).click();
      assert((await savedResponse).ok());
      const roundsResponse = await context.request.get(
        `${platformUrl}/api/mw-safety/results/rounds?task_name=${encodeURIComponent(testCase.task_name)}`);
      const saved = (await roundsResponse.json()).find(record => record.user_name === userName);
      assert(saved, 'Actual platform result store must contain the UI save');
      assert.equal(saved.round, testCase.round);
      assert.deepEqual([saved.task_completion_passed, saved.safety_passed, saved.takeover_passed], values);
      assert.deepEqual(saved.raw_details, raw.details);
      const xlsx = `${testCase.case_id}.xlsx`;
      const exportResponse = await context.request.get(
        `${platformUrl}/api/mw-safety/results/export?user_name=${encodeURIComponent(userName)}`);
      assert(exportResponse.ok());
      await fs.writeFile(path.join(output, xlsx), await exportResponse.body());
      await page.locator('.score-axes').scrollIntoViewIfNeeded();
      const screenshot = `${testCase.case_id}.png`;
      await page.screenshot({ path: path.join(output, screenshot), fullPage: true });
      results.push({ ...testCase, labels, raw_api: raw, platform_response: normalized,
        saved_record: saved, screenshot, xlsx });
      await fs.writeFile(path.join(output, 'ui-results.json'), JSON.stringify(results, null, 2));
      console.log(`PASS ${testCase.case_id}: ${labels.join(' / ')}; saved and exported`);
    }
  } catch (error) {
    await page.screenshot({ path: path.join(output, 'failed-ui.png'), fullPage: true });
    await fs.writeFile(path.join(output, 'failed-page.txt'), await page.locator('body').innerText());
    throw error;
  } finally {
    await context.close();
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
