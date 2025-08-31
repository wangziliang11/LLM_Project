const runBtn = document.getElementById('runBtn');
const inputText = document.getElementById('inputText');
const styleSel = document.getElementById('style');
const maxBeats = document.getElementById('maxBeats');
const result = document.getElementById('result');
const article = document.getElementById('article');

// Debug elements
const debugBar = document.getElementById('debugBar');
const dbgProvider = document.getElementById('dbgProvider');
const dbgProviderFromRespWrap = document.getElementById('dbgProviderFromResp');
const dbgProviderResp = document.getElementById('dbgProviderResp');

async function refreshEnvDebug() {
  try {
    const resp = await fetch('/api/debug/env');
    if (!resp.ok) return;
    const data = await resp.json();
    const prov = data?.router?.provider_chat || data?.router?.chat_type || '-';
    dbgProvider.textContent = prov;
    debugBar.classList.remove('hidden');
  } catch {}
}

window.addEventListener('DOMContentLoaded', refreshEnvDebug);

runBtn.addEventListener('click', async () => {
  const text = inputText.value.trim();
  if (!text) {
    alert('请输入故事文本');
    return;
  }
  runBtn.disabled = true;
  runBtn.textContent = '生成中…';
  dbgProviderFromRespWrap.classList.add('hidden');
  try {
    const resp = await fetch('/api/workflows/wechat_story', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, style: styleSel.value, max_beats: Number(maxBeats.value) })
    });
    if (!resp.ok) throw new Error('请求失败');
    const data = await resp.json();
    article.innerHTML = data.article_html;
    result.classList.remove('hidden');

    // Show provider from response meta if any
    const provResp = data?.meta?.provider_chat;
    if (provResp) {
      dbgProviderResp.textContent = provResp;
      dbgProviderFromRespWrap.classList.remove('hidden');
    }

    window.scrollTo({ top: result.offsetTop - 20, behavior: 'smooth' });
  } catch (e) {
    alert('生成失败：' + e.message);
  } finally {
    runBtn.disabled = false;
    runBtn.textContent = '生成图文';
  }
});