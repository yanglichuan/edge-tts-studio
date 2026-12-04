const STORAGE_FAVORITES_KEY = "edge_tts_studio_favorites";
const STORAGE_THEME_KEY = "edge_tts_studio_theme";
const STORAGE_AUTO_COPY_KEY = "edge_tts_studio_auto_copy";

const PRESET_CONFIGS = {
  standard: { rate: 0, pitch: 0, volume: 0 },
  brisk: { rate: 20, pitch: 4, volume: 5 },
  calm: { rate: -10, pitch: -6, volume: 0 },
  study: { rate: -25, pitch: 0, volume: 10 },
};

const TEXT_TEMPLATES = {
  zh_podcast: {
    voice: "zh-CN-XiaoxiaoNeural",
    text: "大家好，欢迎收听今天的科技播客。借助神经网络语音合成技术，我们可以在几秒钟内生成自然流畅、富有表现力的高质量旁白。",
  },
  en_us: {
    voice: "en-US-AvaNeural",
    text: "Hello everyone! Welcome to Edge-TTS Studio. You can choose from hundreds of neural voices, fine-tune speaking rate and pitch, and preview synced subtitles in real time.",
  },
  en_gb: {
    voice: "en-GB-SoniaNeural",
    text: "Good evening. This is a British English voice demonstration, ideal for audiobooks, presentations, and language learning.",
  },
  bilingual: {
    voice: "en-US-AvaMultilingualNeural",
    text: "你好！Welcome to Edge-TTS Studio. 这是一个支持中英混读的 Multilingual 神经网络音色示例，适合技术分享与双语播客。",
  },
  ja_greeting: {
    voice: "ja-JP-NanamiNeural",
    text: "こんにちは。Edge-TTS スタジオへようこそ。自然な日本語の音声合成と字幕生成を今すぐお試しいただけます。",
  },
};

const state = {
  voices: [],
  favorites: new Set(loadFavorites()),
  selectedVoice: "zh-CN-XiaoxiaoNeural",
  activeLangFilter: "zh-",
  activeGenderFilter: "all",
  searchQuery: "",
  historyRecords: [],
  currentRecordId: null,
  currentSrtText: "",
  parsedCues: [],
  previewBlobUrl: null,
  isBusy: false,
  isLoopEnabled: false,
  audioContext: null,
  analyserNode: null,
  sourceNode: null,
  animationFrameId: null,
};

const dom = {
  statusBadge: document.getElementById("statusBadge"),
  refreshVoicesBtn: document.getElementById("refreshVoicesBtn"),
  themeToggleBtn: document.getElementById("themeToggleBtn"),
  voiceCountLabel: document.getElementById("voiceCountLabel"),
  voiceSearchInput: document.getElementById("voiceSearchInput"),
  genderFilter: document.getElementById("genderFilter"),
  langFilterBar: document.getElementById("langFilterBar"),
  selectedVoiceName: document.getElementById("selectedVoiceName"),
  selectedVoiceMeta: document.getElementById("selectedVoiceMeta"),
  previewSelectedBtn: document.getElementById("previewSelectedBtn"),
  voiceList: document.getElementById("voiceList"),
  resetParamsBtn: document.getElementById("resetParamsBtn"),
  presetBar: document.getElementById("presetBar"),
  rateRange: document.getElementById("rateRange"),
  rateValue: document.getElementById("rateValue"),
  pitchRange: document.getElementById("pitchRange"),
  pitchValue: document.getElementById("pitchValue"),
  volumeRange: document.getElementById("volumeRange"),
  volumeValue: document.getElementById("volumeValue"),
  boundarySelect: document.getElementById("boundarySelect"),
  templateBar: document.getElementById("templateBar"),
  importFileInput: document.getElementById("importFileInput"),
  clearTextBtn: document.getElementById("clearTextBtn"),
  textInput: document.getElementById("textInput"),
  charCountLabel: document.getElementById("charCountLabel"),
  estimatedDurationLabel: document.getElementById("estimatedDurationLabel"),
  quickPreviewBtn: document.getElementById("quickPreviewBtn"),
  synthesizeBtn: document.getElementById("synthesizeBtn"),
  autoCopyToggle: document.getElementById("autoCopyToggle"),
  copyAudioBtn: document.getElementById("copyAudioBtn"),
  downloadAudioLink: document.getElementById("downloadAudioLink"),
  downloadSrtLink: document.getElementById("downloadSrtLink"),
  copySrtBtn: document.getElementById("copySrtBtn"),
  visualizerCanvas: document.getElementById("visualizerCanvas"),
  playerMetaOverlay: document.getElementById("playerMetaOverlay"),
  playPauseBtn: document.getElementById("playPauseBtn"),
  currentTimeLabel: document.getElementById("currentTimeLabel"),
  totalTimeLabel: document.getElementById("totalTimeLabel"),
  seekBar: document.getElementById("seekBar"),
  playbackSpeedSelect: document.getElementById("playbackSpeedSelect"),
  loopToggleBtn: document.getElementById("loopToggleBtn"),
  audioPlayer: document.getElementById("audioPlayer"),
  subtitleCountLabel: document.getElementById("subtitleCountLabel"),
  subtitleTimeline: document.getElementById("subtitleTimeline"),
  historyCountLabel: document.getElementById("historyCountLabel"),
  historyList: document.getElementById("historyList"),
  toastContainer: document.getElementById("toastContainer"),
};

function loadFavorites() {
  try {
    const raw = localStorage.getItem(STORAGE_FAVORITES_KEY);
    return raw ? JSON.parse(raw) : ["zh-CN-XiaoxiaoNeural", "en-US-AvaNeural"];
  } catch {
    return ["zh-CN-XiaoxiaoNeural", "en-US-AvaNeural"];
  }
}

function saveFavorites() {
  localStorage.setItem(STORAGE_FAVORITES_KEY, JSON.stringify([...state.favorites]));
}

function escapeHtml(rawText) {
  return String(rawText)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatSigned(value, unit) {
  const numeric = Number(value);
  return `${numeric >= 0 ? "+" : ""}${numeric}${unit}`;
}

function formatSeconds(totalSeconds) {
  if (!Number.isFinite(totalSeconds) || totalSeconds < 0) {
    return "00:00";
  }
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = Math.floor(totalSeconds % 60);
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

function showToast(message, isError = false) {
  const toast = document.createElement("div");
  toast.className = `toast${isError ? " toast-error" : ""}`;
  toast.textContent = message;
  dom.toastContainer.appendChild(toast);
  setTimeout(() => toast.remove(), 3400);
}

function setBusyState(isBusy, label = "就绪") {
  state.isBusy = isBusy;
  dom.statusBadge.textContent = label;
  dom.statusBadge.classList.toggle("status-busy", isBusy);
  dom.synthesizeBtn.disabled = isBusy;
  dom.quickPreviewBtn.disabled = isBusy;
  dom.previewSelectedBtn.disabled = isBusy;
}

function getCurrentSynthesisParams() {
  return {
    voice: state.selectedVoice,
    rate: Number(dom.rateRange.value),
    pitch: Number(dom.pitchRange.value),
    volume: Number(dom.volumeRange.value),
    boundary: dom.boundarySelect.value,
  };
}

function updateParamLabels() {
  dom.rateValue.textContent = formatSigned(dom.rateRange.value, "%");
  dom.pitchValue.textContent = formatSigned(dom.pitchRange.value, "Hz");
  dom.volumeValue.textContent = formatSigned(dom.volumeRange.value, "%");
  updateTextMetrics();
}

function updateTextMetrics() {
  const text = dom.textInput.value.trim();
  const charCount = text.length;
  const rateFactor = 1 + Number(dom.rateRange.value) / 100;
  const estimatedSec = charCount === 0 ? 0 : Math.max(1, Math.round(charCount / (4.5 * rateFactor)));
  dom.charCountLabel.textContent = `${charCount} / 10000 字`;
  dom.estimatedDurationLabel.textContent = `预计时长 ~${estimatedSec} 秒`;
}

function updateSelectedVoiceBanner() {
  const matched = state.voices.find((v) => v.short_name === state.selectedVoice);
  dom.selectedVoiceName.textContent = state.selectedVoice;
  if (!matched) {
    dom.selectedVoiceMeta.textContent = "已选音色";
    return;
  }
  const traits = matched.personalities.slice(0, 3).join(", ");
  dom.selectedVoiceMeta.textContent = `${matched.locale} · ${matched.gender}${traits ? ` · ${traits}` : ""}`;
}

function getFilteredVoices() {
  const query = state.searchQuery.trim().toLowerCase();
  return state.voices.filter((voice) => {
    if (state.activeGenderFilter !== "all" && voice.gender !== state.activeGenderFilter) {
      return false;
    }
    if (state.activeLangFilter === "favorites" && !state.favorites.has(voice.short_name)) {
      return false;
    }
    if (
      state.activeLangFilter === "multilingual" &&
      !voice.short_name.toLowerCase().includes("multilingual")
    ) {
      return false;
    }
    if (
      state.activeLangFilter !== "all" &&
      state.activeLangFilter !== "favorites" &&
      state.activeLangFilter !== "multilingual" &&
      !voice.locale.startsWith(state.activeLangFilter)
    ) {
      return false;
    }
    if (!query) {
      return true;
    }
    const haystack = [
      voice.short_name,
      voice.locale,
      voice.gender,
      ...voice.personalities,
      ...voice.categories,
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(query);
  });
}

function renderVoiceList() {
  const filtered = getFilteredVoices();
  dom.voiceCountLabel.textContent = `显示 ${filtered.length} / ${state.voices.length}`;

  if (filtered.length === 0) {
    dom.voiceList.innerHTML = '<div class="empty-hint">未找到匹配的音色，请调整筛选条件。</div>';
    return;
  }

  dom.voiceList.innerHTML = filtered
    .map((voice) => {
      const isSelected = voice.short_name === state.selectedVoice;
      const isFav = state.favorites.has(voice.short_name);
      const traits = voice.personalities.slice(0, 2).join(" / ");
      return `
        <div class="voice-item${isSelected ? " selected" : ""}" data-voice="${escapeHtml(voice.short_name)}">
          <div class="voice-main">
            <div class="voice-title">${escapeHtml(voice.short_name)}</div>
            <div class="voice-sub">${escapeHtml(voice.locale)} · ${escapeHtml(voice.gender)}${traits ? ` · ${escapeHtml(traits)}` : ""}</div>
          </div>
          <div class="voice-actions">
            <button class="icon-btn preview-voice-btn" data-voice="${escapeHtml(voice.short_name)}" type="button" title="试听该音色">▶</button>
            <button class="icon-btn fav-voice-btn${isFav ? " fav-active" : ""}" data-voice="${escapeHtml(voice.short_name)}" type="button" title="收藏/取消收藏">★</button>
          </div>
        </div>
      `;
    })
    .join("");
}

async function fetchVoices(forceRefresh = false) {
  setBusyState(true, "加载音色中...");
  try {
    const response = await fetch(`/api/voices${forceRefresh ? "?refresh=1" : ""}`);
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error || "加载音色失败");
    }
    state.voices = payload.voices || [];
    updateSelectedVoiceBanner();
    renderVoiceList();
  } catch (error) {
    showToast(error.message, true);
  } finally {
    setBusyState(false, "就绪");
  }
}

async function previewVoice(voiceName, customText = "") {
  if (state.isBusy) {
    return;
  }
  setBusyState(true, "试听合成中...");
  try {
    const params = getCurrentSynthesisParams();
    const response = await fetch("/api/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...params,
        voice: voiceName,
        text: customText,
      }),
    });
    if (!response.ok) {
      const errPayload = await response.json().catch(() => ({}));
      throw new Error(errPayload.error || "试听失败");
    }
    const audioBlob = await response.blob();
    if (state.previewBlobUrl) {
      URL.revokeObjectURL(state.previewBlobUrl);
    }
    state.previewBlobUrl = URL.createObjectURL(audioBlob);
    loadAudioIntoPlayer(state.previewBlobUrl, `试听 · ${voiceName}`, null, null, "");
    await dom.audioPlayer.play();
  } catch (error) {
    showToast(error.message, true);
  } finally {
    setBusyState(false, "就绪");
  }
}

async function synthesizeFullAudio() {
  const text = dom.textInput.value.trim();
  if (!text) {
    showToast("请先输入待合成文本", true);
    return;
  }
  setBusyState(true, "正在合成音频...");
  try {
    const response = await fetch("/api/synthesize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...getCurrentSynthesisParams(),
        text,
        auto_copy: dom.autoCopyToggle.checked,
      }),
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error || "语音合成失败");
    }
    const record = payload.record;
    loadAudioIntoPlayer(
      payload.audio_url,
      `${record.voice} · 语速 ${formatSigned(record.rate_percent, "%")} · 音调 ${formatSigned(record.pitch_hz, "Hz")}`,
      `${payload.audio_url}?download=1`,
      record.has_subtitles ? `${payload.subtitle_url}?download=1` : null,
      payload.srt || "",
      record.record_id,
    );
    await dom.audioPlayer.play();
    await fetchHistory();
    showToast(
      payload.copied_to_clipboard
        ? "生成成功，MP3 文件已自动复制到剪贴板（可直接 ⌘V 粘贴）"
        : "语音与字幕生成成功",
    );
  } catch (error) {
    showToast(error.message, true);
  } finally {
    setBusyState(false, "就绪");
  }
}

function loadAudioIntoPlayer(
  audioUrl,
  metaText,
  downloadAudioUrl,
  downloadSrtUrl,
  srtText,
  recordId = null,
) {
  dom.audioPlayer.src = audioUrl;
  dom.audioPlayer.playbackRate = Number(dom.playbackSpeedSelect.value);
  dom.audioPlayer.loop = state.isLoopEnabled;
  dom.playerMetaOverlay.textContent = metaText;
  dom.playPauseBtn.disabled = false;
  dom.seekBar.disabled = false;
  state.currentRecordId = recordId;
  dom.copyAudioBtn.disabled = !recordId;

  toggleDownloadLink(dom.downloadAudioLink, downloadAudioUrl);
  toggleDownloadLink(dom.downloadSrtLink, downloadSrtUrl);

  state.currentSrtText = srtText;
  dom.copySrtBtn.disabled = !srtText.trim();
  state.parsedCues = parseSrtCues(srtText);
  renderSubtitleTimeline();
}

function toggleDownloadLink(anchorEl, url) {
  if (url) {
    anchorEl.href = url;
    anchorEl.classList.remove("disabled");
  } else {
    anchorEl.href = "#";
    anchorEl.classList.add("disabled");
  }
}

function parseSrtTimestamp(rawTimestamp) {
  const match = rawTimestamp.trim().match(/^(\d+):(\d+):(\d+)[,.](\d+)$/);
  if (!match) {
    return 0;
  }
  const [, hours, minutes, seconds, millis] = match;
  return Number(hours) * 3600 + Number(minutes) * 60 + Number(seconds) + Number(millis) / 1000;
}

function parseSrtCues(srtText) {
  if (!srtText || !srtText.trim()) {
    return [];
  }
  const blocks = srtText.trim().replace(/\r\n/g, "\n").split(/\n\n+/);
  const cues = [];
  for (const block of blocks) {
    const lines = block.split("\n");
    if (lines.length < 3) {
      continue;
    }
    const timeParts = lines[1].split("-->");
    if (timeParts.length !== 2) {
      continue;
    }
    cues.push({
      start: parseSrtTimestamp(timeParts[0]),
      end: parseSrtTimestamp(timeParts[1]),
      text: lines.slice(2).join(" "),
    });
  }
  return cues;
}

function renderSubtitleTimeline() {
  dom.subtitleCountLabel.textContent = `${state.parsedCues.length} 条字幕`;
  if (state.parsedCues.length === 0) {
    dom.subtitleTimeline.innerHTML = '<div class="empty-hint">暂无字幕数据（快速试听不生成字幕，完整合成会自动生成 SRT）。</div>';
    return;
  }
  dom.subtitleTimeline.innerHTML = state.parsedCues
    .map(
      (cue, index) => `
        <div class="subtitle-cue" data-cue-index="${index}" data-start="${cue.start}">
          <span class="cue-time">${formatSeconds(cue.start)}</span>
          <span>${escapeHtml(cue.text)}</span>
        </div>
      `,
    )
    .join("");
}

function highlightActiveSubtitle(currentTime) {
  const cueElements = dom.subtitleTimeline.querySelectorAll(".subtitle-cue");
  cueElements.forEach((el, index) => {
    const cue = state.parsedCues[index];
    const isActive = cue && currentTime >= cue.start && currentTime <= cue.end + 0.08;
    el.classList.toggle("active", Boolean(isActive));
  });
}

async function fetchHistory() {
  try {
    const response = await fetch("/api/history");
    const payload = await response.json();
    state.historyRecords = payload.records || [];
    renderHistoryList();
  } catch (error) {
    showToast(`读取历史记录失败: ${error.message}`, true);
  }
}

function renderHistoryList() {
  dom.historyCountLabel.textContent = `${state.historyRecords.length} 条记录`;
  if (state.historyRecords.length === 0) {
    dom.historyList.innerHTML = '<div class="empty-hint">暂无历史记录，生成的音频会自动保存在本地 outputs 目录。</div>';
    return;
  }

  dom.historyList.innerHTML = state.historyRecords
    .map((record) => {
      const sizeKb = (record.audio_size_bytes / 1024).toFixed(1);
      const createdTime = new Date(record.created_at).toLocaleTimeString("zh-CN", { hour12: false });
      return `
        <div class="history-item" data-record-id="${escapeHtml(record.record_id)}">
          <div class="history-info">
            <div class="history-text">${escapeHtml(record.text_preview)}</div>
            <div class="history-meta">
              ${escapeHtml(record.voice)} · ${formatSigned(record.rate_percent, "%")} · ${sizeKb} KB · ${createdTime}
            </div>
          </div>
          <div class="history-actions">
            <button class="btn btn-secondary btn-sm history-play-btn" data-id="${escapeHtml(record.record_id)}" type="button">播放</button>
            <button class="btn btn-ghost btn-sm history-copy-btn" data-id="${escapeHtml(record.record_id)}" type="button">复制</button>
            <button class="btn btn-ghost btn-sm history-load-btn" data-id="${escapeHtml(record.record_id)}" type="button">载入</button>
            <button class="btn btn-ghost btn-sm history-delete-btn" data-id="${escapeHtml(record.record_id)}" type="button">删除</button>
          </div>
        </div>
      `;
    })
    .join("");
}

async function playHistoryRecord(recordId) {
  const record = state.historyRecords.find((item) => item.record_id === recordId);
  if (!record) {
    return;
  }
  let srtText = "";
  if (record.has_subtitles) {
    const res = await fetch(`/api/subtitles/${recordId}`);
    if (res.ok) {
      srtText = await res.text();
    }
  }
  loadAudioIntoPlayer(
    `/api/audio/${recordId}`,
    `历史 · ${record.voice}`,
    `/api/audio/${recordId}?download=1`,
    record.has_subtitles ? `/api/subtitles/${recordId}?download=1` : null,
    srtText,
    recordId,
  );
  await dom.audioPlayer.play();
}

async function copyAudioFileToClipboard(recordId) {
  if (!recordId) {
    return;
  }
  try {
    const response = await fetch(`/api/copy-audio/${recordId}`, { method: "POST" });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(payload.error || "复制 MP3 失败");
    }
    showToast("MP3 文件已复制到剪贴板（可直接 ⌘V 粘贴）");
  } catch (error) {
    showToast(error.message, true);
  }
}

function loadRecordIntoEditor(recordId) {
  const record = state.historyRecords.find((item) => item.record_id === recordId);
  if (!record) {
    return;
  }
  state.selectedVoice = record.voice;
  dom.textInput.value = record.text;
  dom.rateRange.value = record.rate_percent;
  dom.pitchRange.value = record.pitch_hz;
  dom.volumeRange.value = record.volume_percent;
  dom.boundarySelect.value = record.boundary;
  updateSelectedVoiceBanner();
  renderVoiceList();
  updateParamLabels();
  showToast("已载入该条历史记录的参数与文本");
}

async function deleteHistoryRecord(recordId) {
  const response = await fetch(`/api/history/${recordId}`, { method: "DELETE" });
  if (!response.ok) {
    showToast("删除记录失败", true);
    return;
  }
  await fetchHistory();
  showToast("已删除历史记录");
}

function setupAudioVisualizer() {
  if (state.audioContext) {
    if (state.audioContext.state === "suspended") {
      state.audioContext.resume();
    }
    return;
  }
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) {
    return;
  }
  state.audioContext = new AudioCtx();
  state.analyserNode = state.audioContext.createAnalyser();
  state.analyserNode.fftSize = 128;
  state.sourceNode = state.audioContext.createMediaElementSource(dom.audioPlayer);
  state.sourceNode.connect(state.analyserNode);
  state.analyserNode.connect(state.audioContext.destination);
  drawVisualizerFrame();
}

function drawVisualizerFrame() {
  const canvas = dom.visualizerCanvas;
  const ctx = canvas.getContext("2d");
  const bufferLength = state.analyserNode ? state.analyserNode.frequencyBinCount : 32;
  const frequencyBins = new Uint8Array(bufferLength);

  const render = () => {
    state.animationFrameId = requestAnimationFrame(render);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (state.analyserNode) {
      state.analyserNode.getByteFrequencyData(frequencyBins);
    }
    const barWidth = canvas.width / bufferLength;
    for (let i = 0; i < bufferLength; i += 1) {
      const ratio = frequencyBins[i] / 255;
      const barHeight = Math.max(4, ratio * (canvas.height - 14));
      const x = i * barWidth;
      const y = canvas.height - barHeight;
      ctx.fillStyle = i % 2 === 0 ? "#f97316" : "#38bdf8";
      ctx.fillRect(x + 2, y, Math.max(2, barWidth - 4), barHeight);
    }
  };
  render();
}

function applyTheme(themeName) {
  document.documentElement.setAttribute("data-theme", themeName);
  dom.themeToggleBtn.textContent = themeName === "dark" ? "浅色模式" : "深色模式";
  localStorage.setItem(STORAGE_THEME_KEY, themeName);
}

function bindEvents() {
  dom.themeToggleBtn.addEventListener("click", () => {
    const nextTheme = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    applyTheme(nextTheme);
  });

  dom.refreshVoicesBtn.addEventListener("click", () => fetchVoices(true));

  dom.voiceSearchInput.addEventListener("input", (event) => {
    state.searchQuery = event.target.value;
    renderVoiceList();
  });

  dom.genderFilter.addEventListener("change", (event) => {
    state.activeGenderFilter = event.target.value;
    renderVoiceList();
  });

  dom.langFilterBar.addEventListener("click", (event) => {
    const button = event.target.closest(".chip");
    if (!button) {
      return;
    }
    dom.langFilterBar.querySelectorAll(".chip").forEach((el) => el.classList.remove("active"));
    button.classList.add("active");
    state.activeLangFilter = button.dataset.lang;
    renderVoiceList();
  });

  dom.voiceList.addEventListener("click", (event) => {
    const previewBtn = event.target.closest(".preview-voice-btn");
    if (previewBtn) {
      event.stopPropagation();
      previewVoice(previewBtn.dataset.voice);
      return;
    }
    const favBtn = event.target.closest(".fav-voice-btn");
    if (favBtn) {
      event.stopPropagation();
      const voiceId = favBtn.dataset.voice;
      if (state.favorites.has(voiceId)) {
        state.favorites.delete(voiceId);
      } else {
        state.favorites.add(voiceId);
      }
      saveFavorites();
      renderVoiceList();
      return;
    }
    const voiceCard = event.target.closest(".voice-item");
    if (voiceCard) {
      state.selectedVoice = voiceCard.dataset.voice;
      updateSelectedVoiceBanner();
      renderVoiceList();
    }
  });

  dom.previewSelectedBtn.addEventListener("click", () => previewVoice(state.selectedVoice));

  [dom.rateRange, dom.pitchRange, dom.volumeRange].forEach((slider) => {
    slider.addEventListener("input", updateParamLabels);
  });

  dom.resetParamsBtn.addEventListener("click", () => {
    dom.rateRange.value = 0;
    dom.pitchRange.value = 0;
    dom.volumeRange.value = 0;
    dom.boundarySelect.value = "SentenceBoundary";
    updateParamLabels();
  });

  dom.presetBar.addEventListener("click", (event) => {
    const button = event.target.closest(".preset-btn");
    if (!button) {
      return;
    }
    const preset = PRESET_CONFIGS[button.dataset.preset];
    if (!preset) {
      return;
    }
    dom.presetBar.querySelectorAll(".preset-btn").forEach((el) => el.classList.remove("active"));
    button.classList.add("active");
    dom.rateRange.value = preset.rate;
    dom.pitchRange.value = preset.pitch;
    dom.volumeRange.value = preset.volume;
    updateParamLabels();
  });

  dom.templateBar.addEventListener("click", (event) => {
    const button = event.target.closest(".chip");
    if (!button) {
      return;
    }
    const template = TEXT_TEMPLATES[button.dataset.template];
    if (!template) {
      return;
    }
    dom.textInput.value = template.text;
    state.selectedVoice = template.voice;
    updateSelectedVoiceBanner();
    renderVoiceList();
    updateTextMetrics();
  });

  dom.importFileInput.addEventListener("change", async (event) => {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    const content = await file.text();
    dom.textInput.value = content.slice(0, 10000);
    updateTextMetrics();
    showToast(`已导入 ${file.name}`);
    event.target.value = "";
  });

  dom.clearTextBtn.addEventListener("click", () => {
    dom.textInput.value = "";
    updateTextMetrics();
  });

  dom.textInput.addEventListener("input", updateTextMetrics);
  dom.textInput.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
      event.preventDefault();
      synthesizeFullAudio();
    }
  });

  dom.quickPreviewBtn.addEventListener("click", () => {
    const snippet = dom.textInput.value.trim().slice(0, 120);
    previewVoice(state.selectedVoice, snippet);
  });

  dom.synthesizeBtn.addEventListener("click", synthesizeFullAudio);

  dom.playPauseBtn.addEventListener("click", () => {
    if (dom.audioPlayer.paused) {
      dom.audioPlayer.play();
    } else {
      dom.audioPlayer.pause();
    }
  });

  dom.audioPlayer.addEventListener("play", () => {
    dom.playPauseBtn.textContent = "❚❚";
    setupAudioVisualizer();
  });

  dom.audioPlayer.addEventListener("pause", () => {
    dom.playPauseBtn.textContent = "▶";
  });

  dom.audioPlayer.addEventListener("loadedmetadata", () => {
    dom.totalTimeLabel.textContent = formatSeconds(dom.audioPlayer.duration);
    dom.seekBar.max = dom.audioPlayer.duration || 100;
  });

  dom.audioPlayer.addEventListener("timeupdate", () => {
    dom.currentTimeLabel.textContent = formatSeconds(dom.audioPlayer.currentTime);
    dom.seekBar.value = dom.audioPlayer.currentTime;
    highlightActiveSubtitle(dom.audioPlayer.currentTime);
  });

  dom.seekBar.addEventListener("input", () => {
    dom.audioPlayer.currentTime = Number(dom.seekBar.value);
  });

  dom.playbackSpeedSelect.addEventListener("change", () => {
    dom.audioPlayer.playbackRate = Number(dom.playbackSpeedSelect.value);
  });

  dom.loopToggleBtn.addEventListener("click", () => {
    state.isLoopEnabled = !state.isLoopEnabled;
    dom.audioPlayer.loop = state.isLoopEnabled;
    dom.loopToggleBtn.textContent = `循环: ${state.isLoopEnabled ? "开" : "关"}`;
  });

  dom.subtitleTimeline.addEventListener("click", (event) => {
    const cueEl = event.target.closest(".subtitle-cue");
    if (!cueEl) {
      return;
    }
    dom.audioPlayer.currentTime = Number(cueEl.dataset.start);
    if (dom.audioPlayer.paused) {
      dom.audioPlayer.play();
    }
  });

  dom.copyAudioBtn.addEventListener("click", () => {
    copyAudioFileToClipboard(state.currentRecordId);
  });

  dom.autoCopyToggle.addEventListener("change", () => {
    localStorage.setItem(STORAGE_AUTO_COPY_KEY, dom.autoCopyToggle.checked ? "1" : "0");
  });

  dom.copySrtBtn.addEventListener("click", async () => {
    if (!state.currentSrtText) {
      return;
    }
    await navigator.clipboard.writeText(state.currentSrtText);
    showToast("已复制 SRT 字幕到剪贴板");
  });

  dom.historyList.addEventListener("click", (event) => {
    const playBtn = event.target.closest(".history-play-btn");
    if (playBtn) {
      playHistoryRecord(playBtn.dataset.id);
      return;
    }
    const copyBtn = event.target.closest(".history-copy-btn");
    if (copyBtn) {
      copyAudioFileToClipboard(copyBtn.dataset.id);
      return;
    }
    const loadBtn = event.target.closest(".history-load-btn");
    if (loadBtn) {
      loadRecordIntoEditor(loadBtn.dataset.id);
      return;
    }
    const deleteBtn = event.target.closest(".history-delete-btn");
    if (deleteBtn) {
      deleteHistoryRecord(deleteBtn.dataset.id);
    }
  });
}

function initApp() {
  applyTheme(localStorage.getItem(STORAGE_THEME_KEY) || "dark");
  const savedAutoCopy = localStorage.getItem(STORAGE_AUTO_COPY_KEY);
  dom.autoCopyToggle.checked = savedAutoCopy !== "0";
  updateParamLabels();
  bindEvents();
  fetchVoices(false);
  fetchHistory();
}

initApp();
