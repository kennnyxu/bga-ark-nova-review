(function () {
  var OLD = document.getElementById('an-loss-panel');
  if (OLD) OLD.remove();

  var VERSION = 'v2.5';
  var isGameStatsPage = /\/gamestats\b/i.test(location.pathname);
  var isPlayerPage = /\/player\b/i.test(location.pathname);
  var pageLabel = isGameStatsPage ? 'gamestats 战绩表' : (isPlayerPage ? 'player 动态流' : '通用页面');
  var hasArkNovaUrlFilter = /game(?:_id)?=1741|arknova/i.test(location.href);

  /* Load persistent user preferences from localStorage */
  var PREF_KEY = 'an_prefs_v2';
  var savedPrefs = {};
  try { savedPrefs = JSON.parse(localStorage.getItem(PREF_KEY) || '{}') || {}; } catch (e) { console.warn('[ArkNova] Failed to load prefs:', e); savedPrefs = {}; }

  function savePrefs() {
    try {
      localStorage.setItem(PREF_KEY, JSON.stringify({
        player: me,
        onlyLoss: onlyLoss,
        stopOnExisting: stopOnExisting,
        batchLimit: batchLimit
      }));
    } catch (e) { console.warn('[ArkNova] Failed to save prefs:', e); }
  }

  /* Detect player name: saved preference -> DOM auto-detect -> prompt only if empty */
  var me = (savedPrefs.player || '').trim().toLowerCase();
  if (!me) {
    var userEl = document.querySelector('#connected_username, #username_header, .bga-user-name, .user-name, #player_name, a[href*="player?id="]');
    if (userEl) me = (userEl.textContent || '').trim().toLowerCase();
  }
  if (!me) {
    var inputMe = prompt('请输入你在 BGA 的玩家名（用于精准识别输局，之后会自动记住）：', '');
    if (inputMe === null) return;
    me = inputMe.trim().toLowerCase();
  }

  var dirHandle = null;
  var existingIds = new Set();
  var corruptedIds = new Set();
  var newlySavedIds = new Set();
  var unavailableIds = new Set();
  var failedIds = new Set();
  var items = [];
  var onlyLoss = typeof savedPrefs.onlyLoss === 'boolean' ? savedPrefs.onlyLoss : true;
  var stopOnExisting = typeof savedPrefs.stopOnExisting === 'boolean' ? savedPrefs.stopOnExisting : true;
  var batchLimit = typeof savedPrefs.batchLimit === 'number' ? savedPrefs.batchLimit : 20;
  var running = false;
  var stopFlag = false;
  var progress = { cur: 0, total: 0, startTs: 0 };
  var statusMsg = '点「⚡ 一键增量同步」自动选文件夹 → 翻页 → 导出新输局，也可分步操作。';
  if (isGameStatsPage && !hasArkNovaUrlFilter) {
    statusMsg = '提示：当前战绩页未锁定 Ark Nova 筛选；如混杂其他游戏，建议先在筛选框选中 Ark Nova。';
  }
  savePrefs();

  function sleep(ms) {
    return new Promise(function (resolve) { setTimeout(resolve, ms); });
  }

  function escapeRegExp(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

  /* Pure helper: check whether the current page already contains a valid local table ID */
  function findExistingHitOnPage(gameItems, existingSet) {
    if (!gameItems || !existingSet || existingSet.size === 0) return null;
    for (var i = 0; i < gameItems.length; i++) {
      if (existingSet.has(gameItems[i].tid)) return gameItems[i].tid;
    }
    return null;
  }

  /* Pure helper: reject empty shells that only contain static "Game log" + "Thinking time evolution" */
  function isCompleteLogText(txt, prevText) {
    if (!txt || txt === prevText) return false;
    if (!/Game log/i.test(txt)) return false;
    if (!/Move\s+\d+\s*:/i.test(txt)) return false;
    if (/End of game/i.test(txt)) return true;
    if (txt.length >= 1800 && /scores\s+-?\d+\./i.test(txt)) return true;
    return false;
  }

  /* Collect unique table IDs present in #gamelist_inner (or main page excluding our panel) */
  function collectPageTableIds() {
    var tids = new Set();
    var table = document.getElementById('gamelist_inner');
    var links = table
      ? table.querySelectorAll('a[href*="table="]')
      : document.querySelectorAll('a[href*="table?table="], a[href*="gamereview?table="]');
    for (var i = 0; i < links.length; i++) {
      var a = links[i];
      if (!table && a.closest('#an-loss-panel')) continue;
      var m = (a.href || '').match(/table=(\d+)/);
      if (m) tids.add(m[1]);
    }
    return tids;
  }

  /* Detect BGA top toast "No more results" flashed when #see_more_tables hits the end */
  function hasNoMoreResultsToast() {
    var nodes = document.querySelectorAll('.head_infomsg_item, .head_info');
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      if (el.closest('#an-loss-panel')) continue;
      var t = (el.textContent || '').replace(/\s+/g, ' ').trim();
      if (/no more results|没有更多结果|没有更多/i.test(t) && isVisible(el)) return true;
    }
    return false;
  }

  /* Pure helper: 4-layer stop protection for BGA pagination */
  function evaluatePaginationStep(prevUniqueCount, curUniqueCount, prevArkCount, curArkCount, noArkStreak, isGameStats, hasNoMoreToast) {
    if (hasNoMoreToast) {
      return { action: 'stop_bottom', noArkStreak: noArkStreak };
    }
    if (curUniqueCount <= prevUniqueCount) {
      return { action: 'stop_bottom', noArkStreak: noArkStreak };
    }
    var delta = curUniqueCount - prevUniqueCount;
    if (isGameStats && delta > 0 && delta < 10) {
      return { action: 'stop_last_partial', noArkStreak: 0 };
    }
    if (curArkCount > prevArkCount) {
      return { action: 'continue', noArkStreak: 0 };
    }
    var nextStreak = noArkStreak + 1;
    if (nextStreak >= 5) {
      return { action: 'stop_no_arknova', noArkStreak: nextStreak };
    }
    return { action: 'continue', noArkStreak: nextStreak };
  }

  /* Pure helper: classify structured BGA /gamestats .simple-score-entry rows */
  function classifyScoreEntries(entries, playerLower) {
    if (!entries || entries.length === 0 || !playerLower) return null;
    var mine = null;
    for (var i = 0; i < entries.length; i++) {
      if ((entries[i].name || '').trim().toLowerCase() === playerLower) {
        mine = entries[i];
        break;
      }
    }
    if (!mine) return null;
    var rankStr = String(mine.rank || '').trim();
    var scoreStr = String(mine.score || '').trim();
    var scoreMatch = scoreStr.match(/-?\d+/);
    var scoreNum = scoreMatch ? parseInt(scoreMatch[0], 10) : null;
    var scoreSuffix = scoreNum !== null ? ' (' + scoreNum + '分)' : '';

    if (/^loser$/i.test(rankStr)) {
      return { isLoss: true, reason: 'Solo负' + scoreSuffix };
    }
    if (/^winner$/i.test(rankStr)) {
      return { isLoss: false, reason: 'Solo胜' + scoreSuffix };
    }
    var rm = rankStr.match(/^(\d+)/);
    if (rm) {
      var rankNum = parseInt(rm[1], 10);
      if (entries.length >= 2) {
        return {
          isLoss: rankNum >= 2,
          reason: '第' + rankNum + '名' + scoreSuffix
        };
      }
      if (scoreNum !== null && scoreNum < 0) {
        return { isLoss: true, reason: 'Solo负' + scoreSuffix };
      }
      return { isLoss: false, reason: 'Solo胜' + scoreSuffix };
    }
    return null;
  }

  /* Dual-layout loss classifier supporting BOTH /gamestats table rows and /player feed items */
  function classifyRow(txt, playerLower) {
    var isLoss = false;
    var reason = '';

    if (playerLower) {
      var esc = escapeRegExp(playerLower);
      var sep = '(?:\\s+-\\s+|\\s*:\\s*|\\s+)';
      var reLoser = new RegExp('\\bLoser' + sep + esc + '(?:' + sep + '(-?\\d+))?', 'i');
      var reWinner = new RegExp('\\bWinner' + sep + esc + '(?:' + sep + '(-?\\d+))?', 'i');
      var reRankBefore = new RegExp('\\b(\\d+)(?:st|nd|rd|th)' + sep + esc + '(?:' + sep + '(-?\\d+))?', 'i');
      var reRankAfter = new RegExp(esc + sep + '\\(?(\\d+)(?:st|nd|rd|th)\\)?', 'i');

      var mLose = txt.match(reLoser);
      var mWin = txt.match(reWinner);
      var mBefore = txt.match(reRankBefore);
      var mAfter = txt.match(reRankAfter);

      if (mLose) {
        isLoss = true;
        reason = 'Solo负' + (mLose[1] !== undefined ? ' (' + mLose[1] + '分)' : '');
      } else if (mWin) {
        isLoss = false;
        reason = 'Solo胜' + (mWin[1] !== undefined ? ' (' + mWin[1] + '分)' : '');
      } else if (mBefore) {
        var rank = parseInt(mBefore[1], 10);
        var score = mBefore[2] !== undefined ? parseInt(mBefore[2], 10) : null;
        var has2nd = /\b2nd[\s\-:]+/i.test(txt);
        if (rank >= 2) {
          isLoss = true;
          reason = '第' + rank + '名' + (score !== null ? ' (' + score + '分)' : '');
        } else if (!has2nd && score !== null && score < 0) {
          isLoss = true;
          reason = 'Solo负 (' + score + '分)';
        } else {
          isLoss = false;
          reason = '第1名' + (score !== null ? ' (' + score + '分)' : '');
        }
      } else if (mAfter) {
        var rankA = parseInt(mAfter[1], 10);
        if (rankA >= 2) {
          isLoss = true;
          reason = '第' + rankA + '名';
        } else {
          isLoss = false;
          reason = '第1名';
        }
      }
    }

    /* Fallback: negative ELO or negative solo pt near player name */
    if (!reason) {
      if (playerLower) {
        var esc2 = escapeRegExp(playerLower);
        var reNearNeg = new RegExp(esc2 + '[\\s\\S]{0,24}?(-\\d+)\\s*(?:elo|pt)', 'i');
        var mNear = txt.match(reNearNeg);
        if (mNear) {
          isLoss = true;
          reason = mNear[1] + ' (扣分)';
        }
      }
      if (!reason) {
        var eloNeg = txt.match(/(-\d+)\s*(?:elo|pt)/i);
        if (eloNeg) {
          isLoss = true;
          reason = eloNeg[0];
        }
      }
    }

    return {
      isLoss: isLoss,
      reason: reason || (isLoss ? '负局' : '胜/未知')
    };
  }

  function scanPageGames() {
    var seen = new Set();
    var res = [];
    var table = document.getElementById('gamelist_inner');

    /* Primary path: exact /gamestats #gamelist_inner table rows */
    if (table) {
      var trs = table.querySelectorAll('tr');
      for (var r = 0; r < trs.length; r++) {
        var tr = trs[r];
        var link = tr.querySelector('a[href*="table="]');
        if (!link) continue;
        var m = (link.href || '').match(/table=(\d+)/);
        if (!m) continue;
        var tid = m[1];
        if (seen.has(tid)) continue;

        var rowTxt = (tr.innerText || '').replace(/\s+/g, ' ').trim();
        if (/table abandoned|已放弃/i.test(rowTxt)) continue;

        var gameNameEl = tr.querySelector('.gamename');
        var gameNameTxt = gameNameEl ? (gameNameEl.textContent || '').trim() : rowTxt;
        if (!/ark\s*nova|方舟动物园/i.test(gameNameTxt) && !hasArkNovaUrlFilter) continue;

        seen.add(tid);
        var entryNodes = tr.querySelectorAll('.simple-score-entry');
        var cls = null;
        if (entryNodes.length > 0) {
          var entries = [];
          for (var e = 0; e < entryNodes.length; e++) {
            var en = entryNodes[e];
            var rkEl = en.querySelector('.rank');
            var nmEl = en.querySelector('.name');
            var scEl = en.querySelector('.score');
            entries.push({
              rank: rkEl ? (rkEl.textContent || '').trim() : '',
              name: nmEl ? (nmEl.textContent || '').trim() : '',
              score: scEl ? (scEl.textContent || '').trim() : ''
            });
          }
          cls = classifyScoreEntries(entries, me);
        }
        if (!cls) cls = classifyRow(rowTxt, me);

        res.push({
          tid: tid,
          isLoss: cls.isLoss,
          reason: cls.reason,
          summary: rowTxt.slice(0, 76),
          url: 'https://boardgamearena.com/gamereview?table=' + tid
        });
      }
      items = res;
      return;
    }

    /* Fallback path: /player activity feed or generic page */
    var links = document.querySelectorAll('a[href*="table?table="], a[href*="gamereview?table="]');
    var pageMentionsArkNova = /ark\s*nova|方舟动物园/i.test(document.body.innerText || '');

    for (var i = 0; i < links.length; i++) {
      var a = links[i];
      if (a.closest('#an-loss-panel')) continue;
      var m2 = a.href.match(/table=(\d+)/);
      if (!m2) continue;
      var tid2 = m2[1];
      if (seen.has(tid2)) continue;

      var row = a.closest('tr') || a.closest('.tableListItem') || a.closest('[id*="post"]') || a.parentElement;
      var txt = (row ? row.innerText : a.innerText || '').replace(/\s+/g, ' ').trim();
      if (/table abandoned|已放弃/i.test(txt)) continue;

      var isArkNovaRow = /ark\s*nova|方舟动物园/i.test(txt);
      var allowRow = isArkNovaRow || hasArkNovaUrlFilter || !pageMentionsArkNova;
      if (!allowRow) continue;

      seen.add(tid2);
      var cls2 = classifyRow(txt, me);
      res.push({
        tid: tid2,
        isLoss: cls2.isLoss,
        reason: cls2.reason,
        summary: txt.slice(0, 76),
        url: 'https://boardgamearena.com/gamereview?table=' + tid2
      });
    }
    items = res;
  }

  /* Scan local folder and validate file integrity (flags empty 870B shells for auto re-download) */
  async function scanLocalFolder() {
    if (!dirHandle) return 0;
    var valid = new Set();
    var corrupt = new Set();
    var readErrors = 0;
    for await (var entry of dirHandle.values()) {
      if (entry.kind !== 'file' || !entry.name.toLowerCase().endsWith('.txt')) continue;
      try {
        var file = await entry.getFile();
        var sample = await file.slice(0, 4096).text();
        var tid = null;
        var m = entry.name.match(/(\d{6,})/);
        if (m) {
          tid = m[1];
        } else {
          var hm = sample.match(/Replay Ark Nova\s*#(\d+)/i);
          if (hm) tid = hm[1];
        }
        if (!tid) continue;
        if (file.size >= 1800 && /Move\s+\d+\s*:/i.test(sample)) {
          valid.add(tid);
          corrupt.delete(tid);
        } else if (!valid.has(tid)) {
          corrupt.add(tid);
        }
      } catch (e) {
        readErrors++;
        console.warn('[ArkNova] Failed to read file:', entry.name, e);
      }
    }
    existingIds = valid;
    corruptedIds = corrupt;
    return readErrors;
  }

  async function saveToFolderOrDownload(tid, text) {
    var filename = 'arknova_' + tid + '.txt';
    if (dirHandle) {
      var fh = await dirHandle.getFileHandle(filename, { create: true });
      var writable = await fh.createWritable();
      await writable.write(text);
      await writable.close();
      existingIds.add(tid);
      corruptedIds.delete(tid);
    } else {
      var blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
      existingIds.add(tid);
      corruptedIds.delete(tid);
    }
  }

  function isVisible(el) {
    if (!el || el.closest('#an-loss-panel')) return false;
    if (el.disabled === true || el.getAttribute('aria-disabled') === 'true') return false;
    if (/\bdisabled\b/i.test(String(el.className || ''))) return false;
    var st = window.getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || st.opacity === '0' || st.pointerEvents === 'none') return false;
    var r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  }

  function getLastGameRect() {
    var gameLinks = Array.prototype.slice.call(
      document.querySelectorAll('a[href*="table?table="], a[href*="gamereview?table="]')
    ).filter(isVisible);
    return gameLinks.length ? gameLinks[gameLinks.length - 1].getBoundingClientRect() : null;
  }

  /* Pure helper: strictly pick closest element below lastGameRect within [minDy, maxDy]; NEVER fall back above */
  function pickClosestBelow(candidates, lastGameRect, minDy, maxDy) {
    if (!candidates || candidates.length === 0) return null;
    var cap = maxDy === undefined ? 600 : maxDy;
    if (lastGameRect) {
      var below = candidates
        .map(function (el) { return { el: el, dy: el.getBoundingClientRect().top - lastGameRect.bottom }; })
        .filter(function (x) { return x.dy >= minDy && x.dy <= cap; })
        .sort(function (a, b) { return a.dy - b.dy; });
      return below.length ? below[0].el : null;
    }
    return candidates[candidates.length - 1];
  }

  function findSeeMoreCandidates() {
    var reText = /^(see more|load more|show more|more games|查看更多|显示更多|加载更多)[\s.…]*$/i;
    var raw = Array.prototype.slice.call(document.querySelectorAll('a, button, span, div')).filter(function (el) {
      if (!isVisible(el)) return false;
      if (el.id === 'see_more_opponents' || el.id === 'see_more_games') return false;
      var t = (el.textContent || '').replace(/\s+/g, ' ').trim();
      return t.length > 0 && t.length <= 28 && reText.test(t);
    });
    var leaves = raw.filter(function (el) {
      return !raw.some(function (other) { return other !== el && el.contains(other); });
    });
    return leaves.map(function (el) { return el.closest('a, button') || el; }).filter(function (el) {
      return isVisible(el) && el.id !== 'see_more_opponents' && el.id !== 'see_more_games';
    });
  }

  function findSeeMoreButton() {
    /* Strategy 0: Exact BGA /gamestats table button (never confuses with #see_more_opponents) */
    if (document.getElementById('gamelist_inner')) {
      var exact = document.getElementById('see_more_tables');
      return (exact && isVisible(exact)) ? exact : null;
    }

    var lastGameRect = getLastGameRect();

    /* Strategy 1: Known BGA IDs / classes strictly anchored below the game list */
    var known = Array.prototype.slice.call(
      document.querySelectorAll('#see_more_tables, a#see_more_tables, #see_more_history, [id*="see_more"], .bga-see-more')
    ).filter(function (el) {
      return isVisible(el) && el.id !== 'see_more_opponents' && el.id !== 'see_more_games';
    });
    if (known.length) {
      var knownHit = pickClosestBelow(known, lastGameRect, -120, 600);
      if (knownHit) return knownHit;
    }

    /* Strategy 2: Innermost leaf text match strictly anchored below last game link */
    var clickables = findSeeMoreCandidates();
    return pickClosestBelow(clickables, lastGameRect, -80, 600);
  }

  function triggerClick(el) {
    var prevOutline = el.style.outline;
    el.style.outline = '2px dashed #ef4444';
    el.scrollIntoView({ behavior: 'instant', block: 'center' });
    try { el.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true, view: window })); } catch (e) { console.warn('[ArkNova] PointerEvent fallback:', e); }
    el.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true, view: window }));
    el.dispatchEvent(new MouseEvent('mouseup', { bubbles: true, cancelable: true, view: window }));
    el.click();
    setTimeout(function () { try { el.style.outline = prevOutline; } catch (e) { console.warn('[ArkNova] Outline restore fallback:', e); } }, 1200);
  }

  function copyDomDiagnostic() {
    var links = Array.prototype.slice.call(document.querySelectorAll('a[href*="table?table="], a[href*="gamereview?table="]'));
    var samples = links.slice(0, 2).map(function (a) {
      var row = a.closest('tr') || a.closest('.tableListItem') || a.closest('[id*="post"]') || a.parentElement;
      return {
        href: a.href,
        rowTag: row ? row.tagName : null,
        rowClass: row ? row.className : null,
        rowText: (row ? row.innerText : a.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 160)
      };
    });
    var seeMore = findSeeMoreCandidates().map(function (el) {
      var r = el.getBoundingClientRect();
      return {
        tag: el.tagName,
        id: el.id || '',
        cls: el.className || '',
        text: (el.textContent || '').replace(/\s+/g, ' ').trim(),
        top: Math.round(r.top),
        height: Math.round(r.height)
      };
    });
    var diag = {
      url: location.href,
      pageType: pageLabel,
      player: me,
      gameLinkCount: links.length,
      parsedCount: items.length,
      existingCount: existingIds.size,
      corruptedCount: corruptedIds.size,
      seeMoreCandidates: seeMore,
      rowSamples: samples
    };
    var jsonStr = JSON.stringify(diag, null, 2);
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(jsonStr).then(function () {
        statusMsg = '✅ 已复制页面 DOM 诊断 JSON，可直接粘贴排查！';
        render();
      }).catch(function () {
        prompt('请手动复制以下 DOM 诊断 JSON：', jsonStr);
      });
    } else {
      prompt('请手动复制以下 DOM 诊断 JSON：', jsonStr);
    }
  }

  /* Wait for full AJAX-populated game log (never accept static empty shell) */
  async function waitForLog(win, tid, prevText, maxMs) {
    var start = Date.now();
    var reRateLimit = /too many requests|rate limit|must be logged in|please log in|access denied/i;
    var reUnavailable = /replay is not available|no log|archive is not available|table not found|this table does not exist/i;
    var lastSeenLen = 0;
    var stableTicks = 0;

    while (Date.now() - start < maxMs) {
      if (stopFlag) return { status: 'stopped' };
      if (win.closed) return { status: 'window_closed' };
      try {
        if (win.location && win.location.href.indexOf(tid) !== -1 && win.document && win.document.readyState === 'complete') {
          var txt = win.document.body ? (win.document.body.innerText || '') : '';
          if (txt && txt !== prevText) {
            if (reRateLimit.test(txt) && !/Move\s+\d+\s*:/i.test(txt)) {
              return { status: 'rate_limited' };
            }
            if (reUnavailable.test(txt) && !/Move\s+\d+\s*:/i.test(txt)) {
              return { status: 'unavailable', reason: '无日志/回放不可用' };
            }
            if (isCompleteLogText(txt, prevText)) {
              return { status: 'ok', text: txt };
            }
            /* Stability fallback for games with Move lines that may omit "End of game" (e.g. conceded) */
            if (/Move\s+\d+\s*:/i.test(txt) && txt.length >= 1800) {
              if (txt.length === lastSeenLen) {
                stableTicks++;
                if (stableTicks >= 3) return { status: 'ok', text: txt };
              } else {
                lastSeenLen = txt.length;
                stableTicks = 0;
              }
            }
          }
        }
      } catch (e) {
        if (e && e.name !== 'SecurityError') console.warn('[ArkNova] waitForLog poll error:', e);
      }
      await sleep(500);
    }
    try {
      var last = win.document && win.document.body ? (win.document.body.innerText || '') : '';
      if (isCompleteLogText(last, prevText) || (/Move\s+\d+\s*:/i.test(last) && last.length >= 1800 && last !== prevText)) {
        return { status: 'ok', text: last };
      }
    } catch (e) {
      if (e && e.name !== 'SecurityError') console.warn('[ArkNova] waitForLog final check error:', e);
    }
    return { status: 'timeout' };
  }

  var panel = document.createElement('div');
  panel.id = 'an-loss-panel';
  panel.style.cssText = 'position:fixed;top:16px;right:16px;width:450px;max-height:86vh;overflow:auto;z-index:999999;background:#0f172a;color:#f1f5f9;border:1px solid #38bdf8;border-radius:12px;padding:14px;font-family:sans-serif;font-size:13px;box-shadow:0 12px 32px rgba(0,0,0,0.55);';

  function escHtml(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  async function pickFolderInteractive() {
    if (!window.showDirectoryPicker) {
      alert('当前浏览器不支持直接写入文件夹，请使用最新版 Chrome 或 Edge（未选文件夹时将退回到浏览器默认下载）。');
      return false;
    }
    try {
      dirHandle = await window.showDirectoryPicker({ mode: 'readwrite' });
      statusMsg = '正在扫描本地文件夹并校验日志完整性...';
      render();
      var readErrors = await scanLocalFolder();
      var hit = findExistingHitOnPage(items, existingIds);
      var msg = '✅ 已绑定「' + dirHandle.name + '」：有效日志 ' + existingIds.size + ' 局';
      if (corruptedIds.size > 0) msg += '，发现残缺/空壳 ' + corruptedIds.size + ' 局（导出时将自动重下修复）';
      if (readErrors > 0) msg += '（⚠️ ' + readErrors + ' 个文件读取失败）';
      msg += '。';
      if (hit && stopOnExisting) msg += ' 当前页已含本地记录 #' + hit + '，增量模式可直接跳过翻页！';
      statusMsg = msg;
      render();
      return true;
    } catch (e) {
      if (e.name !== 'AbortError') statusMsg = '选择文件夹失败：' + e.message;
      render();
      return false;
    }
  }

  async function runPagination() {
    scanPageGames();
    if (stopOnExisting && existingIds.size > 0) {
      var preHit = findExistingHitOnPage(items, existingIds);
      if (preHit) {
        statusMsg = '✅ 当前页已包含本地已有对局 #' + preHit + '，增量翻页已自动跳过（如需补抓更早历史请取消勾选「遇本地已有ID即停翻」）。';
        render();
        return { stoppedBy: 'existing', hit: preHit };
      }
    }

    running = true;
    stopFlag = false;
    progress = { cur: 0, total: 0, startTs: 0 };
    var clicks = 0;
    var noArkStreak = 0;
    var hasTable = !!document.getElementById('gamelist_inner');
    var stoppedByExisting = null;
    var stoppedByNoArk = false;
    var stoppedByPartial = false;

    while (!stopFlag && clicks < 80) {
      var prevUniqueCount = collectPageTableIds().size;
      var prevArkCount = items.length;
      var btn = findSeeMoreButton();
      if (!btn) {
        window.scrollTo(0, document.body.scrollHeight);
        await sleep(800);
        btn = findSeeMoreButton();
        if (!btn) break;
      }
      var btnText = (btn.textContent || '').replace(/\s+/g, ' ').trim();
      if (/no more|没有更多|end of/i.test(btnText)) break;

      clicks++;
      var tagDesc = btn.tagName.toLowerCase() + (btn.id ? '#' + btn.id : '');
      statusMsg = '正在翻页（第 ' + clicks + ' 次点击 ' + tagDesc + '），已加载 ' + prevUniqueCount + ' 条记录...';
      render();
      triggerClick(btn);

      var curUniqueCount = prevUniqueCount;
      var sawNoMoreToast = false;
      for (var w = 0; w < 15; w++) {
        if (stopFlag) break;
        await sleep(300);
        if (hasNoMoreResultsToast()) {
          sawNoMoreToast = true;
          break;
        }
        curUniqueCount = collectPageTableIds().size;
        if (curUniqueCount > prevUniqueCount) {
          scanPageGames();
          break;
        }
      }
      if (stopFlag) break;

      scanPageGames();
      var step = evaluatePaginationStep(
        prevUniqueCount,
        curUniqueCount,
        prevArkCount,
        items.length,
        noArkStreak,
        hasTable,
        sawNoMoreToast
      );
      noArkStreak = step.noArkStreak;

      if (step.action === 'stop_bottom') break;
      if (step.action === 'stop_last_partial') {
        stoppedByPartial = true;
        break;
      }
      if (step.action === 'stop_no_arknova') {
        stoppedByNoArk = true;
        break;
      }
      if (stopOnExisting && existingIds.size > 0) {
        var hit = findExistingHitOnPage(items, existingIds);
        if (hit) {
          stoppedByExisting = hit;
          break;
        }
      }
      await sleep(500);
    }

    scanPageGames();
    running = false;
    var lossCount = items.filter(function (x) { return x.isLoss; }).length;
    var result;
    if (stopFlag) {
      statusMsg = '⏹ 已手动停止翻页。共加载 ' + items.length + ' 局有效 Ark Nova，其中输局 ' + lossCount + ' 局。';
      result = { stoppedBy: 'manual' };
    } else if (stoppedByExisting) {
      statusMsg = '✅ 已碰到本地已有对局 #' + stoppedByExisting + '，增量翻页自动停止！共加载 ' + items.length + ' 局，其中输局 ' + lossCount + ' 局。';
      result = { stoppedBy: 'existing', hit: stoppedByExisting };
    } else if (stoppedByNoArk) {
      statusMsg = '⏹ 连续 5 页未发现新的 Ark Nova 对局，已自动停止（建议先在筛选框锁定 Ark Nova）。共加载 ' + items.length + ' 局，其中输局 ' + lossCount + ' 局。';
      result = { stoppedBy: 'no_arknova' };
    } else if (stoppedByPartial) {
      statusMsg = '✅ 已加载到最后一页（尾页不足 10 条，自动停止）！共 ' + items.length + ' 局有效 Ark Nova，其中输局 ' + lossCount + ' 局。';
      result = { stoppedBy: 'bottom' };
    } else {
      statusMsg = '✅ 已翻页到底！共加载 ' + items.length + ' 局有效 Ark Nova，其中输局 ' + lossCount + ' 局。';
      result = { stoppedBy: 'bottom' };
    }
    render();
    return result;
  }

  async function runExportQueue(targets, label) {
    if (!dirHandle && window.showDirectoryPicker) {
      var okDir = confirm('你还没选择本地保存文件夹，无法进行本地查重与直存。\n点击「确定」立即选择文件夹，点击「取消」使用浏览器默认下载。');
      if (okDir) {
        var picked = await pickFolderInteractive();
        if (!picked) return;
      }
    }
    var queue = targets.filter(function (x) { return !existingIds.has(x.tid) && !unavailableIds.has(x.tid); });
    if (batchLimit > 0 && queue.length > batchLimit) {
      queue = queue.slice(0, batchLimit);
    }
    if (queue.length === 0) {
      statusMsg = '✅ 当前批次没有待导出对局（本地文件夹均已存在有效日志）！';
      render();
      return;
    }
    var win = window.open('about:blank', 'an_export_win');
    if (!win) {
      alert('弹窗被浏览器拦截，请允许 boardgamearena.com 弹出窗口后重试。');
      return;
    }

    running = true;
    stopFlag = false;
    progress = { cur: 0, total: queue.length, startTs: Date.now() };
    var saved = 0;
    var skipped = 0;
    var rateLimited = false;
    var winClosed = false;
    var lastTxt = '';

    for (var i = 0; i < queue.length; i++) {
      if (stopFlag) break;
      if (win.closed) { winClosed = true; break; }
      var it = queue[i];
      if (existingIds.has(it.tid)) { skipped++; progress.cur = i + 1; continue; }
      var tagAction = corruptedIds.has(it.tid) ? '修复重下' : label;
      statusMsg = '正在' + tagAction + ' (' + (i + 1) + '/' + queue.length + ')：#' + it.tid + '（' + it.reason + '）...';
      render();
      win.location.href = it.url;
      await sleep(1600);
      var res = await waitForLog(win, it.tid, lastTxt, 20000);
      progress.cur = i + 1;

      if (res.status === 'ok') {
        lastTxt = res.text;
        await saveToFolderOrDownload(it.tid, res.text);
        newlySavedIds.add(it.tid);
        failedIds.delete(it.tid);
        saved++;
      } else if (res.status === 'rate_limited') {
        rateLimited = true;
        failedIds.add(it.tid);
        stopFlag = true;
        break;
      } else if (res.status === 'unavailable') {
        unavailableIds.add(it.tid);
        failedIds.delete(it.tid);
        skipped++;
      } else if (res.status === 'window_closed') {
        winClosed = true;
        break;
      } else if (res.status === 'timeout') {
        failedIds.add(it.tid);
        skipped++;
      } else {
        break;
      }
      if (i < queue.length - 1 && !stopFlag) {
        var jitter = 2500 + Math.floor(Math.random() * 1500);
        await sleep(jitter);
      }
    }

    try { if (!win.closed) win.close(); } catch (e) { console.warn('[ArkNova] Could not close export window:', e); }
    running = false;
    progress = { cur: 0, total: 0, startTs: 0 };
    if (rateLimited) {
      statusMsg = '⚠️ 检测到 BGA 限流或登录失效，已熔断停止！本次新保存 ' + saved + ' 局，请稍后继续。';
      alert('检测到 BGA 限流或登录失效，已自动暂停以保护账号。请稍后再试。');
    } else if (winClosed) {
      statusMsg = '⚠️ 临时回放标签页已关闭，导出已暂停（本次已保存 ' + saved + ' 局，再点可断点续传）。';
    } else {
      statusMsg = (stopFlag ? '⏹ 已停止。' : '✅ 本批完成！') + '新保存 ' + saved + ' 局' + (dirHandle ? ('到「' + dirHandle.name + '」') : '到下载目录') + (skipped ? ('，跳过 ' + skipped + ' 局') : '') + (failedIds.size ? ('（' + failedIds.size + ' 局可点重试）') : '') + '。';
    }
    render();
  }

  function render() {
    var list = onlyLoss ? items.filter(function (x) { return x.isLoss; }) : items;
    var pending = list.filter(function (x) { return !existingIds.has(x.tid) && !unavailableIds.has(x.tid); });
    var failedItems = items.filter(function (x) { return failedIds.has(x.tid) && !existingIds.has(x.tid); });
    var plannedCount = batchLimit > 0 ? Math.min(batchLimit, pending.length) : pending.length;

    /* Sort pending/corrupted/failed games to top; valid already-saved games sink to bottom */
    var sortedList = list.slice().sort(function (a, b) {
      var aDone = existingIds.has(a.tid) ? 1 : 0;
      var bDone = existingIds.has(b.tid) ? 1 : 0;
      return aDone - bDone;
    });

    var progressHtml = '';
    if (running && progress.total > 0) {
      var pct = Math.min(100, Math.round((progress.cur / progress.total) * 100));
      var etaStr = '';
      if (progress.cur > 0 && progress.startTs > 0) {
        var elapsedSec = (Date.now() - progress.startTs) / 1000;
        var avgSec = elapsedSec / progress.cur;
        var remSec = Math.max(0, Math.round(avgSec * (progress.total - progress.cur)));
        etaStr = ' · 预计剩余 ~' + remSec + 's';
      }
      progressHtml =
        '<div style="margin-bottom:8px;">' +
          '<div style="display:flex;justify-content:space-between;font-size:11px;color:#94a3b8;margin-bottom:3px;"><span>导出进度 ' + progress.cur + '/' + progress.total + etaStr + '</span><span>' + pct + '%</span></div>' +
          '<div style="height:6px;background:#1e293b;border-radius:999px;overflow:hidden;"><div style="height:100%;width:' + pct + '%;background:linear-gradient(90deg,#38bdf8,#22c55e);"></div></div>' +
        '</div>';
    }

    panel.innerHTML =
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">' +
        '<div><strong>方舟动物园输局归档 ' + VERSION + '</strong> <span style="font-size:11px;padding:1px 6px;border-radius:999px;background:#1e293b;color:#38bdf8;">' + escHtml(pageLabel) + '</span></div>' +
        '<button id="an-close" style="background:none;border:none;color:#94a3b8;font-size:16px;cursor:pointer;">✕</button>' +
      '</div>' +
      '<div style="font-size:12px;color:#94a3b8;margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;">' +
        '<span>待存 <b style="color:#f1f5f9;">' + pending.length + '</b> / 筛选 ' + list.length + '（页共 ' + items.length + '）</span>' +
        '<span>玩家：<b style="color:#e2e8f0;">' + escHtml(me || '未设置') + '</b> <button id="an-edit-player" style="background:none;border:none;color:#38bdf8;cursor:pointer;font-size:11px;padding:0;">[改名]</button></span>' +
      '</div>' +
      (!running
        ? '<button id="an-oneclick" style="width:100%;margin-bottom:6px;background:linear-gradient(135deg,#0284c7,#16a34a);color:#fff;border:none;padding:8px 12px;border-radius:8px;cursor:pointer;font-weight:700;font-size:13px;">⚡ 一键增量同步（选目录 → 翻页 → 导出）</button>'
        : '') +
      '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;">' +
        '<button id="an-pick-dir" style="background:#0284c7;color:#fff;border:none;padding:6px 10px;border-radius:6px;cursor:pointer;font-weight:600;font-size:12px;">' +
          (dirHandle ? ('📁 ' + escHtml(dirHandle.name) + ' (' + existingIds.size + ')') : '① 选择文件夹') +
        '</button>' +
        (running
          ? '<button id="an-stop" style="background:#dc2626;color:#fff;border:none;padding:6px 12px;border-radius:6px;cursor:pointer;font-weight:600;font-size:12px;">⏹ 停止</button>'
          : '<button id="an-scroll-all" style="background:#7c3aed;color:#fff;border:none;padding:6px 10px;border-radius:6px;cursor:pointer;font-weight:600;font-size:12px;">② 自动翻页</button>' +
            '<button id="an-export-all" style="background:#16a34a;color:#fff;border:none;padding:6px 10px;border-radius:6px;cursor:pointer;font-weight:600;font-size:12px;">③ 导出本批 (' + plannedCount + ')</button>') +
      '</div>' +
      (failedItems.length && !running
        ? '<div style="margin-bottom:8px;"><button id="an-retry-failed" style="background:#d97706;color:#fff;border:none;padding:5px 10px;border-radius:6px;cursor:pointer;font-weight:600;font-size:12px;">🔁 重试失败局 (' + failedItems.length + ')</button></div>'
        : '') +
      '<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:8px;font-size:12px;color:#cbd5e1;">' +
        '<label style="display:flex;align-items:center;gap:4px;cursor:pointer;"><input id="an-toggle" type="checkbox" ' + (onlyLoss ? 'checked' : '') + '> 仅输局</label>' +
        '<label style="display:flex;align-items:center;gap:4px;cursor:pointer;"><input id="an-stop-existing" type="checkbox" ' + (stopOnExisting ? 'checked' : '') + '> 遇本地已有ID即停翻</label>' +
        '<label style="display:flex;align-items:center;gap:4px;">上限 <select id="an-batch-limit" style="background:#1e293b;color:#f1f5f9;border:1px solid #334155;border-radius:4px;padding:2px 4px;font-size:12px;">' +
          '<option value="5"' + (batchLimit === 5 ? ' selected' : '') + '>5</option>' +
          '<option value="10"' + (batchLimit === 10 ? ' selected' : '') + '>10</option>' +
          '<option value="20"' + (batchLimit === 20 ? ' selected' : '') + '>20</option>' +
          '<option value="50"' + (batchLimit === 50 ? ' selected' : '') + '>50</option>' +
          '<option value="0"' + (batchLimit === 0 ? ' selected' : '') + '>全部</option>' +
        '</select></label>' +
      '</div>' +
      progressHtml +
      (statusMsg ? '<div style="margin-bottom:8px;padding:7px 10px;border-radius:6px;background:#1e293b;color:#7dd3fc;font-size:12px;line-height:1.45;">' + escHtml(statusMsg) + '</div>' : '') +
      (sortedList.length === 0
        ? '<div style="color:#94a3b8;padding:12px 0;">当前页未匹配到符合条件的对局，可点「② 自动翻页」或取消勾选仅输局。</div>'
        : sortedList.map(function (it) {
            var exists = existingIds.has(it.tid);
            var isNew = newlySavedIds.has(it.tid);
            var isCorrupt = corruptedIds.has(it.tid) && !exists;
            var isUnavail = unavailableIds.has(it.tid);
            var isFailed = failedIds.has(it.tid) && !exists;
            var badge = isNew ? ' ✅新存' : (exists ? ' 📁已有' : (isCorrupt ? ' ⚠️残缺重下' : (isUnavail ? ' ⏭️无日志' : (isFailed ? ' ⚠️超时' : ''))));
            return '<div style="border-top:1px solid #1e293b;padding:7px 0;display:flex;justify-content:space-between;gap:8px;opacity:' + (exists && !isNew ? '0.48' : '1') + ';">' +
              '<div style="flex:1;min-width:0;">' +
                '<div style="font-weight:600;color:' + (it.isLoss ? '#fca5a5' : '#86efac') + ';">#' + escHtml(it.tid) + ' · ' + escHtml(it.reason) + badge + '</div>' +
                '<div style="color:#94a3b8;font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + escHtml(it.summary) + '</div>' +
              '</div>' +
              '<a href="' + escHtml(it.url) + '" target="_blank" style="align-self:center;background:#334155;color:#e2e8f0;padding:4px 8px;border-radius:6px;text-decoration:none;font-size:11px;white-space:nowrap;">查看</a>' +
            '</div>';
          }).join('')) +
      '<div style="margin-top:10px;padding-top:8px;border-top:1px solid #1e293b;display:flex;justify-content:space-between;align-items:center;">' +
        '<span style="font-size:11px;color:#64748b;">限速保护：2.5s–4s 随机间隔</span>' +
        '<button id="an-dom-diag" style="background:#1e293b;color:#94a3b8;border:1px solid #334155;padding:3px 8px;border-radius:5px;cursor:pointer;font-size:11px;">🔍 复制页面DOM诊断</button>' +
      '</div>';

    panel.querySelector('#an-close').onclick = function () { stopFlag = true; panel.remove(); };
    panel.querySelector('#an-toggle').onchange = function (e) { onlyLoss = e.target.checked; savePrefs(); render(); };
    panel.querySelector('#an-stop-existing').onchange = function (e) { stopOnExisting = e.target.checked; savePrefs(); render(); };
    panel.querySelector('#an-batch-limit').onchange = function (e) { batchLimit = parseInt(e.target.value, 10); savePrefs(); render(); };
    panel.querySelector('#an-dom-diag').onclick = copyDomDiagnostic;
    panel.querySelector('#an-pick-dir').onclick = pickFolderInteractive;

    panel.querySelector('#an-edit-player').onclick = function () {
      var next = prompt('请输入你在 BGA 的玩家名：', me);
      if (next !== null && next.trim()) {
        me = next.trim().toLowerCase();
        savePrefs();
        scanPageGames();
        render();
      }
    };

    var stopBtn = panel.querySelector('#an-stop');
    if (stopBtn) {
      stopBtn.onclick = function () { stopFlag = true; statusMsg = '正在停止当前任务...'; render(); };
    }

    var retryBtn = panel.querySelector('#an-retry-failed');
    if (retryBtn) {
      retryBtn.onclick = function () { runExportQueue(failedItems, '重试导出'); };
    }

    var scrollBtn = panel.querySelector('#an-scroll-all');
    if (scrollBtn) {
      scrollBtn.onclick = function () { runPagination(); };
    }

    var exportBtn = panel.querySelector('#an-export-all');
    if (exportBtn) {
      exportBtn.onclick = function () { runExportQueue(pending, '导出'); };
    }

    var oneClickBtn = panel.querySelector('#an-oneclick');
    if (oneClickBtn) {
      oneClickBtn.onclick = async function () {
        if (!dirHandle && window.showDirectoryPicker) {
          var ok = await pickFolderInteractive();
          if (!ok) return;
        }
        await runPagination();
        if (stopFlag) { render(); return; }
        var curList = onlyLoss ? items.filter(function (x) { return x.isLoss; }) : items;
        var curPending = curList.filter(function (x) { return !existingIds.has(x.tid) && !unavailableIds.has(x.tid); });
        await runExportQueue(curPending, '增量导出');
      };
    }
  }

  scanPageGames();
  document.body.appendChild(panel);
  render();
})();
