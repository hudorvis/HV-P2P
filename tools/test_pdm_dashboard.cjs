const {
  chromium
} = require('playwright'), fs = require('fs'), assert = require('node:assert/strict');
// Optional integration check with Playwright and Chromium. All device endpoints are intercepted.
async function dashboard(length) {
  const path = require('node:path');
  const base = path.resolve(__dirname, '..');
  const root = path.join(base, fs.readdirSync(base).find(s => s.startsWith('HV_P2P_PDM_v')), 'web') + '/';
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_EXECUTABLE || undefined
  });
  try {
    const p = await browser.newPage({
      viewport: {
        width: 1330,
        height: 840
      },
      acceptDownloads: true
    })
    const errors = [],
      posts = [],
      t0 = 1794233000000;
    let rows = Array.from({
        length
      }, (_, i) => [1000 + i * 500, t0 + 1000 + i * 500, i === 0 ? 35 : 47 + (i % 5) / 10, 49, 24, i === 3 ? null : 12]),
      names = {
        ch1: 'A',
        ch2: 'B',
        ch3: 'C',
        ch4: 'D'
      },
      log = {
        sample_period_ms: 500,
        log_hours: 12
      },
      cal = {
        calibration_version: 2,
        actuals: [null, null, null, null],
        thresholds: Array.from({
          length: 4
        }, () => ({
          low: 0,
          high: 52,
          saved: true
        })),
        offsets: [.75, 0, 0, 0]
      };
    let down = false;
    p.setDefaultTimeout(5000);
    p.on('pageerror', e => {
      errors.push(e.message);
      console.log('browser error', e.message)
    })
    await p.route('**/*', async route => {
      const request = route.request(),
        url = new URL(request.url()),
        path = url.pathname,
        body = request.postDataJSON();
      if (path == '/' || path == '/pdm.js') return route.fulfill({
        path: root + (path == '/' ? 'index.html' : 'pdm.js'),
        contentType: path == '/' ? 'text/html' : 'application/javascript'
      });
      if (down) return route.fulfill({
        status: 503,
        json: {
          error: 'offline'
        }
      });
      if (body) posts.push([path, body])
      const [t, utc_ms, v48_1, v48_2, v24, v12] = rows.at(-1), after = +url.searchParams.get('after');
      if (path == '/api/voltages') return route.fulfill({
        json: {
          role: 'pdm',
          boot: 'boot1',
          generation: 1,
          t,
          utc_ms,
          now_t: t,
          now_utc_ms: utc_ms,
          stored_through: 0,
          sd_ok: false,
          log_healthy: false,
          ...log,
          v48_1,
          v48_2,
          v24,
          v12,
          calibration_version: cal.calibration_version,
          alarms: ['OK', 'OK', 'OK', 'OK'],
          recent: rows.filter(row => row[0] > after).slice(0, 32),
          more: rows.filter(row => row[0] > after).length > 32,
          gap: length === 240 && !after,
          fw_version: 'test'
        }
      });
      if (path == '/api/names') {
        Object.assign(names, body || {});
        return route.fulfill({
          json: {
            ok: true,
            ...names
          }
        })
      }
      if (path == '/api/logcfg') {
        Object.assign(log, body || {});
        return route.fulfill({
          json: {
            ok: true,
            ...log
          }
        })
      }
      if (path == '/api/calibration') {
        if (body) {
          const c = body.channel - 1;
          cal.thresholds[c] = {
            low: body.low,
            high: body.high,
            saved: true
          };
          if ('actual' in body) {
            cal.actuals[c] = body.actual;
            cal.offsets[c] = body.actual - rows.at(-1)[2 + c]
          };
          cal.calibration_version++
        }
        return route.fulfill({
          json: {
            ok: true,
            ...cal
          }
        })
      }
      return route.fulfill({
        status: 404,
        json: {}
      })
    })
    await p.goto('http://127.0.0.1:12345/');
    await p.waitForFunction(() => document.querySelector('#status-text').textContent == 'Live' && calibrationReady)
    await p.waitForFunction(n => active().length === n, length);
    const live = await p.locator('.live').allTextContents()
    console.log('initial readings', live, 'ring rows available', rows.length, 'retained', await p.evaluate(() => active().length))
    assert.equal(await p.locator('.trace').count(), 4)
    assert(live[0].includes('48.15'))
    await p.locator('.channel-settings').first().click();
    await p.waitForFunction(() => !document.querySelector('#channel-settings-save').disabled);
    await p.fill('#channel-name', 'Rack A');
    await p.fill('#modal-low', '40');
    await p.fill('#modal-actual', '48.75')
    await p.click('#channel-settings-save');
    await p.waitForFunction(() => !document.querySelector('#channel-settings-modal').open);
    assert.equal(names.ch1, 'Rack A');
    assert.equal(cal.thresholds[0].low, 40);
    assert.equal(cal.actuals[0], 48.75);
    await p.click('#btn-log-settings');
    await p.waitForFunction(() => !document.querySelector('#log-save').disabled)
    await p.selectOption('#log-hours', '3');
    await p.selectOption('#log-interval', '250');
    await p.click('#log-save')
    await p.waitForFunction(() => !document.querySelector('#log-modal').open)
    assert.deepEqual(log, {
      log_hours: 3,
      sample_period_ms: 250
    });
    console.log('settings PASS', JSON.stringify(posts));
    await p.click('#btn-log-settings');
    await p.click('#log-modal summary');
    const [dl] = await Promise.all([p.waitForEvent('download'), p.click('#btn-export-csv')]);
    await p.click('#log-modal [data-close-modal]')
    const csv = fs.readFileSync(await (await dl).path(), 'utf8').trim().split('\n')
    console.log('CSV samples per channel', (csv.length - 1) / 4, 'expected', rows.length)
    assert(csv.some(s => s.includes('"Rack A",48.750')))
    down = true;
    await p.waitForFunction(() => document.querySelector('#status-text').textContent == 'Offline');
    down = false;
    await p.waitForFunction(() => document.querySelector('#status-text').textContent == 'Live');
    console.log('offline/reconnect PASS', JSON.stringify(errors));
    assert.equal(errors.length, 0);
    assert.equal(csv.length, rows.length * 4 + 1)
    console.log('CHROMIUM_PDM_DASHBOARD_PASS')
  } finally {
    await browser.close()
  }
}
dashboard(5).then(() => dashboard(240)).catch(e => {
  console.error(e);
  process.exitCode = 1
})
