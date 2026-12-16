import { expect, test } from '@playwright/test';

const SHOTS_DIR = 'test-results/shots';

test.describe('Sightline demo story (idea.md 2.4)', () => {
  test('walks Atlas, Op Profiler, Report, Counter, Self-scout, and About modal', async ({ page }) => {
    await page.goto('/');

    // 1. Default Atlas (FlyQuest Red)
    const heading = page.locator('h1.atlas-title');
    await expect(heading).toContainText('FlyQuest Red');
    await expect(heading).toContainText('Utility Atlas');

    const evidence = page.locator('.evidence-badge .evidence-counts').first();
    await expect(evidence).toContainText(/n = \d+\/\d+ .*rounds/);
    const chipText = (await evidence.textContent()) ?? '';
    const chipMatch = chipText.match(/n = (\d+)\/(\d+) ([^,]+), (\d+)/);
    expect(chipMatch).not.toBeNull();
    if (chipMatch !== null) {
      expect(Number(chipMatch[1])).toBeGreaterThan(0);
      expect(Number(chipMatch[4])).toBeGreaterThan(0);
      expect(chipMatch[3]).toContain('defender');
      expect(chipMatch[3]).toContain('rounds');
    }
    // Keyboard-only phase switching: roving tabindex plus ArrowRight/ArrowLeft
    const phaseGroup = page.getByRole('radiogroup', { name: 'Round phase' });
    const allPhase = phaseGroup.getByRole('radio', { name: 'All', exact: true });
    await allPhase.focus();
    await page.keyboard.press('ArrowRight');
    const prePhase = phaseGroup.getByRole('radio', { name: 'Pre-plant' });
    await expect(prePhase).toHaveAttribute('aria-checked', 'true');
    await expect(prePhase).toBeFocused();
    await expect(page).toHaveURL(/phase=pre/);
    await page.keyboard.press('ArrowLeft');
    await expect(allPhase).toHaveAttribute('aria-checked', 'true');

    await expect(page.locator('.canvas-overlay')).toHaveCount(0);

    const canvas = page.locator('canvas.heatmap-canvas').first();
    await expect(canvas).toBeVisible();

    // Ensure map canvas fits inside 1080p viewport without below-fold scroll
    const canvasBox = await canvas.boundingBox();
    expect(canvasBox).not.toBeNull();
    if (canvasBox !== null) {
      expect(canvasBox.y + canvasBox.height).toBeLessThanOrEqual(1080);
    }

    // Verify canvas is painted (non-uniform pixels)
    const initialSnapshot = await canvas.evaluate((el) => {
      if (!(el instanceof HTMLCanvasElement)) return { url: '', nonBg: 0 };
      const ctx = el.getContext('2d');
      if (ctx === null) return { url: '', nonBg: 0 };
      const data = ctx.getImageData(0, 0, el.width, el.height).data;
      let nonBg = 0;
      for (let i = 0; i < data.length; i += 16) {
        const r = data[i] ?? 0;
        const g = data[i + 1] ?? 0;
        const b = data[i + 2] ?? 0;
        if (r !== 7 || g !== 13 || b !== 25) {
          nonBg += 1;
        }
      }
      return { url: el.toDataURL('image/png'), nonBg };
    });
    expect(initialSnapshot.nonBg).toBeGreaterThan(200);

    await page.screenshot({ path: `${SHOTS_DIR}/01-atlas.png` });

    // Click a setup fingerprint in the sidebar
    const firstFp = page.locator('button.fp-card').first();
    await expect(firstFp).toBeVisible();
    await firstFp.click();
    await expect(firstFp).toHaveAttribute('aria-pressed', 'true');

    // Switch layer to cast positions
    const castBtn = page.getByRole('radio', { name: /Cast positions/i });
    await castBtn.click();
    await expect(castBtn).toHaveAttribute('aria-checked', 'true');
    await expect(page.locator('.atlas-subtitle')).toContainText('Exact cast positions');

    const includeLowBtn = page.getByRole('button', { name: /Include \d+ low-sample abilities/i });
    if (await includeLowBtn.isVisible()) {
      await includeLowBtn.click();
      await expect(includeLowBtn).toHaveCount(0);
    }

    // Wait for canvas repaint after toggling low-sample groups
    await page.waitForTimeout(100);
    const castFullSnapshot = await canvas.evaluate((el) =>
      el instanceof HTMLCanvasElement ? el.toDataURL('image/png') : '',
    );

    // Set time slider Start to 20s and assert cells/canvas changed
    const startSlider = page.locator('#time-min-range');
    await startSlider.fill('20');
    await expect(page.locator('.atlas-subtitle')).toContainText('Window: 20s to 100s');
    await page.waitForTimeout(100);

    const cast20sSnapshot = await canvas.evaluate((el) =>
      el instanceof HTMLCanvasElement ? el.toDataURL('image/png') : '',
    );
    expect(cast20sSnapshot).not.toBe(castFullSnapshot);

    await page.screenshot({ path: `${SHOTS_DIR}/02-atlas-cast-20s.png` });

    // 2. Op Profiler (first window 0-20 s)
    await page.getByRole('button', { name: 'Op Profiler' }).click();
    await expect(page.locator('h1.atlas-title')).toContainText('Operator and Odin Profiler');
    await expect(page.getByRole('tab', { name: /0-20 s/ })).toHaveAttribute('aria-selected', 'true');

    const opWindowSummary = page.getByTestId('op-window-summary');
    await expect(opWindowSummary).toBeVisible();
    await expect(opWindowSummary).toContainText(/\d+%/);
    await expect(opWindowSummary).toContainText(/n=\d+/);

    // The Op headline may only claim a tendency with >= 10 rounds of evidence
    const opHeadline = page.getByTestId('op-headline');
    await expect(opHeadline).toBeVisible();
    const headlineText = (await opHeadline.textContent()) ?? '';
    const headlineN = headlineText.match(/n=(\d+) rounds/);
    expect(headlineN).not.toBeNull();
    if (headlineText.includes('Operator is at') && headlineN !== null) {
      expect(Number(headlineN[1])).toBeGreaterThanOrEqual(10);
    }

    const calloutRows = page.locator('.op-callout-row');
    if ((await calloutRows.count()) > 0) {
      await expect(calloutRows.first()).toContainText(/n=\d+\/\d+ rounds/);
    }

    await page.screenshot({ path: `${SHOTS_DIR}/03-op-profiler.png` });

    // 3. Scouting Report + print media styles
    await page.getByRole('button', { name: 'Report' }).click();
    const reportPages = page.locator('article.report-page');
    await expect(reportPages.first()).toBeVisible();
    await expect(reportPages.first()).toContainText('1. Default Utility Setups');
    await expect(reportPages.first()).toContainText('2. Operator Habits');
    await expect(reportPages.first()).toContainText('3. Pistol Round Tendencies');
    await expect(reportPages.first()).toContainText('4. Top Three Exploitable Patterns');

    await page.screenshot({ path: `${SHOTS_DIR}/04-report.png` });

    await page.emulateMedia({ media: 'print' });
    const topbarDisplay = await page.locator('header.topbar').evaluate((el) => getComputedStyle(el).display);
    expect(topbarDisplay).toBe('none');
    const pageBg = await reportPages.first().evaluate((el) => getComputedStyle(el).backgroundColor);
    expect(pageBg).toBe('rgb(255, 255, 255)');
    await page.emulateMedia({ media: 'screen' });

    // 4. Counter plan (>= 60% card with n >= 10, no chatbot/free-text input)
    await page.getByRole('button', { name: 'Counter' }).click();
    await expect(page.locator('h1.atlas-title')).toContainText('Anti-Strat Counter Plan');
    await expect(page.locator('input[type="text"], textarea')).toHaveCount(0);

    const counterCards = page.getByTestId('counter-card');
    await expect(counterCards.first()).toBeVisible();
    const firstCardPill = await counterCards.first().locator('.counter-support-pill').textContent();
    expect(firstCardPill).not.toBeNull();
    const pillMatch = (firstCardPill ?? '').match(/(\d+)%\s*\(n=(\d+)\/(\d+)\s*rounds\)/);
    expect(pillMatch).not.toBeNull();
    if (pillMatch !== null) {
      expect(Number(pillMatch[1])).toBeGreaterThanOrEqual(60);
      expect(Number(pillMatch[3])).toBeGreaterThanOrEqual(10);
    }

    await page.screenshot({ path: `${SHOTS_DIR}/05-counter.png` });

    // 5. Self-scout (Cloud9 GC)
    await page.getByRole('button', { name: 'Self-scout' }).click();
    await expect(page.locator('h1.atlas-title')).toContainText('Self-Scout: Cloud9 GC');
    const entropyLabel = page.getByTestId('entropy-label');
    await expect(entropyLabel).toBeVisible();
    await expect(entropyLabel).toHaveText(/readable|mixed|varied/i);

    // Self-scout evidence chip must not render a fake n = X/X self-fraction
    const ssEvidence = page.locator('.selfscout-page > .view-toolbar .evidence-counts').first();
    await expect(ssEvidence).toBeVisible();
    const ssChipText = (await ssEvidence.textContent()) ?? '';
    expect(ssChipText).toMatch(/n = \d+ rounds, \d+ matches?/);
    expect(ssChipText).not.toMatch(/n = (\d+)\/\1 rounds/);

    await page.screenshot({ path: `${SHOTS_DIR}/06-selfscout.png` });

    // 6. About & method dialog + attribution
    await page.getByRole('button', { name: /About & method/i }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText(
      'Match data is provided by GRID. This project is not endorsed by Riot Games.',
    );
    await page.keyboard.press('Escape');
    await expect(dialog).toHaveCount(0);
  });
});
