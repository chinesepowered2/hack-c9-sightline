import { expect, test } from '@playwright/test';

test.describe('demo footage capture', () => {
  test('scene-1 cold open on the Atlas', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('h1.atlas-title')).toContainText('FlyQuest Red');
    const canvas = page.locator('canvas.heatmap-canvas').first();
    await expect(canvas).toBeVisible();
    await page.waitForTimeout(2500);
    const box = await canvas.boundingBox();
    if (box !== null) {
      await page.mouse.move(box.x + box.width * 0.3, box.y + box.height * 0.35, { steps: 40 });
      await page.waitForTimeout(2000);
      await page.mouse.move(box.x + box.width * 0.62, box.y + box.height * 0.55, { steps: 60 });
      await page.waitForTimeout(2500);
      await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.8, { steps: 50 });
    }
    await page.waitForTimeout(6000);
  });

  test('scene-2 fingerprint, layers, time slider', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('h1.atlas-title')).toContainText('FlyQuest Red');
    const fp = page.locator('button.fp-card', { hasText: 'Jazzyk1ns' }).first();
    await expect(fp).toBeVisible();
    await page.waitForTimeout(1500);
    await fp.click();
    await expect(fp).toHaveAttribute('aria-pressed', 'true');
    await page.waitForTimeout(4000);
    const canvas = page.locator('canvas.heatmap-canvas').first();
    const box = await canvas.boundingBox();
    if (box !== null) {
      await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.45, { steps: 30 });
    }
    await page.waitForTimeout(2500);
    const castBtn = page.getByRole('radio', { name: /Cast positions/i });
    await castBtn.click();
    await expect(page.locator('.atlas-subtitle')).toContainText('Exact cast positions');
    await page.waitForTimeout(3500);
    const landingBtn = page.getByRole('radio', { name: /Landing spots/i });
    await landingBtn.click();
    await page.waitForTimeout(2500);
    await page.locator('#time-min-range').fill('20');
    await expect(page.locator('.atlas-subtitle')).toContainText('Window: 20s');
    await page.waitForTimeout(4000);
    await page.locator('#time-min-range').fill('0');
    await page.waitForTimeout(2500);
  });

  test('scene-3 Op Profiler windows', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: 'Op Profiler' }).click();
    await expect(page.locator('h1.atlas-title')).toContainText('Operator and Odin Profiler');
    await expect(page.getByTestId('op-window-summary')).toBeVisible();
    await page.waitForTimeout(4000);
    const table = page.locator('.table-scroll').first();
    if (await table.isVisible()) {
      await table.scrollIntoViewIfNeeded();
      await page.waitForTimeout(3500);
    }
    const cluster = page.locator('.op-cluster-card').first();
    if (await cluster.isVisible()) {
      await cluster.scrollIntoViewIfNeeded();
      await cluster.hover();
      await page.waitForTimeout(3000);
    }
    await page.getByRole('tab', { name: /20-40 s/ }).click();
    await page.waitForTimeout(3000);
    await page.getByRole('tab', { name: /0-20 s/ }).click();
    await expect(page.getByRole('tab', { name: /0-20 s/ })).toHaveAttribute('aria-selected', 'true');
    await page.waitForTimeout(6000);
    await page.mouse.wheel(0, -600);
    await page.waitForTimeout(2500);
  });

  test('scene-4 counter cards on Split', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: 'Counter' }).click();
    await expect(page.locator('h1.atlas-title')).toContainText('Anti-Strat Counter Plan');
    await page.locator('#counter-map-select').selectOption('split');
    const card = page.locator('[data-testid="counter-card"]', { hasText: 'toxic-screen' }).first();
    await expect(card).toBeVisible();
    await page.waitForTimeout(3000);
    await card.scrollIntoViewIfNeeded();
    await page.waitForTimeout(2500);
    const why = card.locator('details.counter-why summary');
    await why.click();
    await page.waitForTimeout(6000);
    await why.click();
    await page.waitForTimeout(1500);
    await page.mouse.wheel(0, 400);
    await page.waitForTimeout(3500);
  });

  test('scene-5 the printable report', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: 'Report' }).click();
    const pages = page.locator('article.report-page');
    await expect(pages.first()).toBeVisible();
    await page.waitForTimeout(3000);
    await page.mouse.wheel(0, 700);
    await page.waitForTimeout(2500);
    await page.mouse.wheel(0, 700);
    await page.waitForTimeout(2500);
    await page.emulateMedia({ media: 'print' });
    await page.waitForTimeout(3500);
    await page.emulateMedia({ media: 'screen' });
    await page.mouse.wheel(0, -1400);
    await page.waitForTimeout(2500);
  });

  test('scene-6 self-scout both rosters', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: 'Self-scout' }).click();
    await expect(page.locator('h1.atlas-title')).toContainText('Self-Scout: Cloud9 GC');
    await page.locator('#selfscout-map-select').selectOption('haven');
    await expect(page.getByTestId('entropy-label')).toBeVisible();
    await page.waitForTimeout(4500);
    await page.mouse.wheel(0, 500);
    await page.waitForTimeout(3000);
    await page.mouse.wheel(0, -500);
    await page.locator('#selfscout-team-select').selectOption('79');
    await expect(page.locator('h1.atlas-title')).toContainText('Self-Scout: Cloud9');
    await page.waitForTimeout(6000);
  });
});