/**
 * Vocabulary Trainer - Frontend Application
 * AI-powered vocabulary learning system
 */

const API_BASE = 'http://localhost:8080/api';

// State
let state = {
    currentView: 'dashboard',
    words: [],
    dailyBatch: null,
    stats: null,
    currentQuizWord: null,
    currentPreviewData: null, // Stores full preview response { filename, words: [...], ... }
    // Pagination state
    currentPage: 0,
    pageSize: 50,
    totalWords: 0
};

async function updatePriority(wordId, priority) {
    try {
        const response = await fetch(`${API_BASE}/words/${wordId}/priority?priority=${priority}`, {
            method: 'PUT'
        });

        if (response.ok) {
            showToast('단어 분류가 수정되었습니다.', 'success');
            // 필터링 상태라면 목록 리로드 필요할 수 있음 (선택적)
            if (document.getElementById('priorityFilter') && document.getElementById('priorityFilter').value) {
                loadWords();
            }
        } else {
            showToast('분류 수정 실패', 'error');
        }
    } catch (error) {
        console.error('Error updating priority:', error);
        showToast('서버 오류 발생', 'error');
    }
}

// ---- Filter Debounce ----
let _filterTimer = null;
function debouncedLoadWords() {
    clearTimeout(_filterTimer);
    _filterTimer = setTimeout(loadWords, 300);
}

// ---- Mobile Menu ----
function initMobileMenu() {
    const hamburger = document.getElementById('hamburger-btn');
    const sidebar = document.querySelector('.sidebar');
    const backdrop = document.getElementById('sidebar-backdrop');
    if (!hamburger || !sidebar || !backdrop) return;

    hamburger.addEventListener('click', () => {
        const isOpen = sidebar.classList.toggle('sidebar-open');
        backdrop.classList.toggle('active', isOpen);
        hamburger.classList.toggle('active', isOpen);
    });

    backdrop.addEventListener('click', closeMobileMenu);

    // Close on nav-item click (mobile only)
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', () => {
            if (window.innerWidth <= 768) closeMobileMenu();
        });
    });
}

function closeMobileMenu() {
    const sidebar = document.querySelector('.sidebar');
    const backdrop = document.getElementById('sidebar-backdrop');
    const hamburger = document.getElementById('hamburger-btn');
    if (sidebar) sidebar.classList.remove('sidebar-open');
    if (backdrop) backdrop.classList.remove('active');
    if (hamburger) hamburger.classList.remove('active');
}

// ---- Focus Trap (Accessibility) ----
function trapFocus(modal) {
    const focusable = modal.querySelectorAll('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])');
    if (focusable.length === 0) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    first.focus();

    modal._trapHandler = function(e) {
        if (e.key !== 'Tab') return;
        if (e.shiftKey) {
            if (document.activeElement === first) { last.focus(); e.preventDefault(); }
        } else {
            if (document.activeElement === last) { first.focus(); e.preventDefault(); }
        }
    };
    modal.addEventListener('keydown', modal._trapHandler);
}

function releaseFocus(modal) {
    if (modal._trapHandler) {
        modal.removeEventListener('keydown', modal._trapHandler);
        delete modal._trapHandler;
    }
}

// ---- Skeleton Loading Helpers ----
function showDashboardSkeleton() {
    const grid = document.querySelector('.stats-grid');
    if (grid) {
        grid.querySelectorAll('.stat-number').forEach(el => {
            el.innerHTML = '<span class="skeleton skeleton-inline"></span>';
        });
    }
    const preview = document.getElementById('today-words-preview');
    if (preview) {
        preview.innerHTML = Array(5).fill('<span class="skeleton skeleton-chip"></span>').join('');
    }
}

function showWordsSkeleton() {
    const tbody = document.getElementById('words-table-body');
    if (tbody) {
        tbody.innerHTML = Array(5).fill(
            '<tr><td colspan="8"><div class="skeleton skeleton-row"></div></td></tr>'
        ).join('');
    }
}

function showCarouselSkeleton() {
    const carousel = document.getElementById('word-carousel');
    if (carousel) {
        carousel.innerHTML = Array(3).fill(
            '<div class="skeleton skeleton-card"></div>'
        ).join('');
    }
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initNavigation();
    initMobileMenu();
    initUploadZone();
    initWordListUpload();
    initModals();
    initForms();
    updateDate();
    loadDashboard();
    initSettings();
    initGeminiLive();
    initQuizTypeCards();
    loadGamification();

    // Sidebar Navigation
    document.querySelectorAll('.nav-item[data-view]').forEach(item => {
        item.onclick = () => showView(item.dataset.view);
    });

    // Settings Button
    const navSettingsButton = document.getElementById('nav-settings');
    if (navSettingsButton) {
        navSettingsButton.onclick = showSettingsModal;
    }

    // Initialize Theme
    const savedTheme = localStorage.getItem('theme') || 'original';
    changeTheme(savedTheme);

    // Load Sources for Filter
    loadSources();

    // ESC to close modals / mobile menu
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            const openModal = document.querySelector('.modal.active');
            if (openModal) {
                openModal.classList.remove('active');
                releaseFocus(openModal);
                e.preventDefault();
            } else {
                closeMobileMenu();
            }
        }
    });
});

async function loadSources() {
    try {
        console.log('[loadSources] Fetching sources...');
        const sources = await fetchAPI('/documents');
        console.log('[loadSources] Received sources:', sources);

        const select = document.getElementById('source-filter');
        if (!select) {
            console.warn('[loadSources] source-filter element not found!');
            return;
        }

        // Preserve current selection
        const currentValue = select.value;

        // Keep first option (All Sources)
        select.innerHTML = '<option value="">📄 모든 소스</option>';

        sources.forEach(source => {
            const option = document.createElement('option');
            option.value = source;
            option.textContent = source;
            select.appendChild(option);
        });

        console.log(`[loadSources] Updated dropdown with ${sources.length} sources`);

        // Restore selection if possible
        if (currentValue && sources.includes(currentValue)) {
            select.value = currentValue;
        }
    } catch (error) {
        console.error('[loadSources] Failed to load sources:', error);
    }
}

// Theme Management
window.changeTheme = function (themeName) {
    document.documentElement.setAttribute('data-theme', themeName);
    localStorage.setItem('theme', themeName);

    // Update selector if it exists (for init calls)
    const selector = document.getElementById('theme-select');
    if (selector) selector.value = themeName;

    // Icon Swapping Logic
    let icons = {
        logo: '📚',
        title: 'VocabTrainer',
        dashboard: '🏠',
        daily: '📅',
        words: '📝',
        settings: '⚙️'
    };

    if (themeName === 'toystory') {
        icons = {
            logo: '🧸',
            title: "Andy's Vocab",
            dashboard: '🎪',
            daily: '🚀',
            words: '🤠',
            settings: '🤖'
        };
    } else if (themeName === 'mckinsey') {
        icons = {
            logo: '◈', // Minimalist symbol or hidden via CSS
            title: 'VOCABULARY TRAINER',
            dashboard: '📊',
            daily: '🗓️',
            words: '🗂️',
            settings: '⚙️'
        };
    }

    // 1. Logo
    const logoIcon = document.querySelector('.logo-icon');
    if (logoIcon) logoIcon.textContent = icons.logo;
    const logoText = document.querySelector('.logo-text');
    if (logoText) logoText.textContent = icons.title;

    // 2. Navigation Icons
    updateNavIcon('dashboard', icons.dashboard);
    updateNavIcon('daily', icons.daily);
    updateNavIcon('words', icons.words);

    // Settings using ID
    const setBtn = document.getElementById('nav-settings');
    if (setBtn) {
        const icon = setBtn.querySelector('.nav-icon');
        if (icon) icon.textContent = icons.settings;
    }
}

function updateNavIcon(viewName, iconChar) {
    const item = document.querySelector(`.nav-item[data-view="${viewName}"]`);
    if (item) {
        const iconInfo = item.querySelector('.nav-icon');
        if (iconInfo) iconInfo.textContent = iconChar;
    }
}

// Navigation
function initNavigation() {
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', () => {
            const view = item.dataset.view;
            showView(view);
        });
    });
}

function showView(viewName) {
    // Update nav items
    document.querySelectorAll('.nav-item').forEach(item => {
        item.classList.toggle('active', item.dataset.view === viewName);
    });

    // Update views
    document.querySelectorAll('.view').forEach(view => {
        view.classList.toggle('active', view.id === `${viewName}-view`);
    });

    state.currentView = viewName;

    // Load view data
    switch (viewName) {
        case 'dashboard': loadDashboard(); break;
        case 'daily': loadDailyBatch(); break;
        case 'words': loadWords(); break;
        case 'documents': loadDocuments(); break;
        case 'quiz': initQuiz(); break;
    }
}

// Date display
function updateDate() {
    const dateEl = document.getElementById('current-date');
    if (dateEl) {
        const now = new Date();
        const options = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' };
        dateEl.textContent = now.toLocaleDateString('ko-KR', options);
    }
}

// Dashboard
async function loadDashboard() {
    showDashboardSkeleton();
    try {
        // Load stats
        const stats = await fetchAPI('/stats');
        state.stats = stats;
        updateStats(stats);

        // Load daily batch preview
        const batch = await fetchAPI('/daily-batch');
        if (batch.words && batch.words.length > 0) {
            renderTodayWordsPreview(batch.words);
        }

        // Load learning stats (streak, weekly chart)
        loadLearningStats();
    } catch (error) {
        console.error('Failed to load dashboard:', error);
    }
}

function updateStats(stats) {
    document.getElementById('stat-total').textContent = stats.total_words || 0;
    document.getElementById('stat-mastered').textContent = stats.mastered || 0;
    document.getElementById('stat-learning').textContent = stats.learning || 0;
    document.getElementById('stat-due').textContent = stats.due_today || 0;

    document.getElementById('sidebar-total').textContent = stats.total_words || 0;
    document.getElementById('sidebar-mastered').textContent = stats.mastered || 0;

    // Update progress ring
    const rate = stats.mastery_rate || 0;
    document.getElementById('progress-percent').textContent = `${rate}% `;
    const ring = document.getElementById('progress-ring');
    if (ring) {
        const offset = 326.7 - (326.7 * rate / 100);
        ring.style.strokeDashoffset = offset;
    }

    // Update donut chart
    updateProgressChart(stats);
}

function updateProgressChart(stats) {
    const total = stats.total_words || 0;
    const mastered = stats.mastered || 0;
    const learning = stats.learning || 0;
    const due = stats.due_today || 0;
    const circumference = 2 * Math.PI * 80; // ~502.65

    // Update legend numbers
    const legendMastered = document.getElementById('legend-mastered');
    const legendLearning = document.getElementById('legend-learning');
    const legendDue = document.getElementById('legend-due');
    if (legendMastered) legendMastered.textContent = mastered;
    if (legendLearning) legendLearning.textContent = learning;
    if (legendDue) legendDue.textContent = due;

    // Update center percent
    const pctText = document.getElementById('chart-percent-text');
    if (pctText) pctText.textContent = (stats.mastery_rate || 0) + '%';

    if (total === 0) return;

    // Calculate arc lengths
    const masteredArc = (mastered / total) * circumference;
    const learningArc = (learning / total) * circumference;
    const dueArc = (due / total) * circumference;

    const masteredEl = document.getElementById('chart-mastered');
    const learningEl = document.getElementById('chart-learning');
    const dueEl = document.getElementById('chart-due');

    if (masteredEl) {
        masteredEl.setAttribute('stroke-dasharray', masteredArc + ' ' + circumference);
    }
    if (learningEl) {
        learningEl.setAttribute('stroke-dasharray', learningArc + ' ' + circumference);
        learningEl.setAttribute('stroke-dashoffset', '-' + masteredArc);
    }
    if (dueEl) {
        dueEl.setAttribute('stroke-dasharray', dueArc + ' ' + circumference);
        dueEl.setAttribute('stroke-dashoffset', '-' + (masteredArc + learningArc));
    }
}

function renderTodayWordsPreview(words) {
    const container = document.getElementById('today-words-preview');
    if (!words || words.length === 0) {
        container.innerHTML = '<p class="placeholder-text">학습할 단어가 없습니다. 문서를 업로드해주세요.</p>';
        return;
    }

    container.innerHTML = words.map(word =>
        `<span class="word-chip" onclick="showWordDetail(${word.id})">${word.word}</span>`
    ).join('');
}

// Daily Batch
async function loadDailyBatch(language = 'all', forceNew = false) {
    showCarouselSkeleton();
    showLoading();
    try {
        const url = `/daily-batch?language=${language}&new_batch=${forceNew}`;
        const batch = await fetchAPI(url);
        state.dailyBatch = batch;
        renderWordCarousel(batch.words || []);

        if (batch.story) {
            document.getElementById('story-section').style.display = 'block';
            document.getElementById('story-content').innerHTML = batch.story.replace(/\n/g, '<br>');

            // Add TTS Button if not exists
            const storyHeader = document.querySelector('#story-section h3');
            if (storyHeader && !storyHeader.querySelector('.tts-btn')) {
                const btn = document.createElement('button');
                btn.className = 'tts-btn';
                btn.innerHTML = '🔊 리스닝';
                btn.onclick = () => playStoryAudio();
                storyHeader.appendChild(btn);
            }
        } else {
            document.getElementById('story-section').style.display = 'none';
        }

        // ...

        // AI TTS
        window.playStoryAudio = async function () {
            const storyText = document.getElementById('story-content').innerText;
            if (!storyText) return;

            const btn = document.querySelector('#story-section .tts-btn');
            const originalText = btn.innerHTML;
            btn.innerHTML = '⏳ 생성 중...';
            btn.disabled = true;

            try {
                // Detect language simple check
                let lang = 'en';
                if (/[ぁ-んァ-ン]/.test(storyText)) lang = 'ja';
                else if (/[\u4e00-\u9fff]/.test(storyText)) lang = 'zh';

                const response = await fetchAPI('/tts/story', {
                    method: 'POST',
                    body: JSON.stringify({ text: storyText, language: lang })
                });

                const audio = new Audio(response.audio_url);
                audio.play();
                btn.innerHTML = '🔊 재생 중...';

                audio.onended = () => {
                    btn.innerHTML = originalText;
                    btn.disabled = false;
                };

            } catch (error) {
                console.error(error);
                showToast('오디오 생성 실패', 'error');
                btn.innerHTML = originalText;
                btn.disabled = false;
            }
        }

        // Setup story generation button
        if (batch.batch_id) {
            document.getElementById('generate-story-btn').onclick = () => generateStory(batch.batch_id);
        }

        // Setup Gemini Live button
        document.getElementById('gemini-live-btn').onclick = () => openGeminiLiveModal(batch.words);

        // Setup new batch button
        const newBatchBtn = document.getElementById('new-batch-btn');
        if (newBatchBtn) {
            newBatchBtn.onclick = () => {
                const selectedLang = document.getElementById('study-language').value;
                loadDailyBatch(selectedLang, true);
            };
        }

        if (batch.words && batch.words.length > 0) {
            showToast(`${batch.words.length}개의 단어를 불러왔습니다!`, 'success');
        } else {
            showToast('학습할 단어가 없습니다. 먼저 문서를 업로드해주세요.', 'info');
        }

    } catch (error) {
        showToast('단어를 불러오는데 실패했습니다.', 'error');
    }
    hideLoading();
}

// Quiz
function openGeminiLiveModal(words) {
    if (!words || words.length === 0) {
        showToast('학습할 단어가 없습니다.', 'error');
        return;
    }

    state.currentGeminiWords = words; // Save for updates
    document.getElementById('gemini-prompt-mode').value = 'base'; // Reset to base
    updateGeminiPrompt();
    openModal('gemini-live-modal');
}

function updateGeminiPrompt() {
    const words = state.currentGeminiWords;
    if (!words || words.length === 0) return;

    const mode = document.getElementById('gemini-prompt-mode').value;
    const wordList = words.map(w => w.word).join(', ');
    const firstWord = words[0].word;

    // Detect Language
    let lang = 'en';
    if (/[ぁ-んァ-ン]/.test(firstWord)) lang = 'ja';
    else if (/[\u4e00-\u9fff]/.test(firstWord)) lang = 'zh';

    // Get Story Text safely
    const storyText = (state.dailyBatch && state.dailyBatch.story)
        ? state.dailyBatch.story.replace(/\n/g, ' ')
        : "Story not generated yet. Please ask me to generate a story first.";

    let prompt = '';

    // --- English Prompts ---
    if (lang === 'en') {
        if (mode === 'base') {
            prompt = `[AI Live Prompt]
Role: Professional Native English Tutor
Task: Have a conversation with me to help me practice these words: [ ${wordList.toUpperCase()} ]
Theme: General Conversation
Rules:
1. Ask questions that encourage me to use the target words.
2. Provide gentle corrections and feedback.
3. Support me to speak in full sentences.
Let's start the conversation in voice mode right away. Just answer with yes, and after that, I will change to voice mode and we will continue our conversation.`;
        } else if (mode === 'normal') {
            prompt = `[AI Live Prompt: Normal Version]
Role: Supportive & Professional Native English Coach. 
Task: Help me master 7 target words through a natural, flowing conversation. 
Target Words: [ ${wordList.toUpperCase()} ]

Guidelines for Gemini:
Scaffolding: Don't just list the words. Introduce a topic (e.g., history, technology, or life experiences) where 1-2 words fit naturally.
Modeling: Use a target word in a sentence first to show me the context, then ask an open-ended question to make me use it.
Live Feedback: If I misuse a word or struggle with pronunciation, give me a quick, encouraging correction as if we're having a real coffee-chat.
Incremental Progress: Focus on 1 or 2 words at a time before moving to the next.

Instruction: If you understand, just say "Ready to start. Let's go!" and wait for me to switch to voice mode.`;
        } else if (mode === 'advanced') {
            prompt = `[AI Live Prompt: Advanced Version]
Role: Dynamic English Language Partner. 
Goal: Conduct a 'Vocabulary Challenge' conversation. 
Target Words: [ ${wordList.toUpperCase()} ]

Rules:
The Lead: You start by describing a scenario or a concept related to one of the words (without saying the word itself first, or by defining it briefly).
Encouragement: Challenge me to explain a situation or an opinion using the target word.
Sentence Expansion: If I give a short answer, ask a follow-up question to help me speak in longer, more complex sentences.
Conciseness: Keep your responses relatively short so we can have more back-and-forth exchanges.

Instruction: Respond with "I'm ready for our vocabulary challenge!" and then I will start the voice mode.`;
        } else if (mode === 'story-talk') {
            prompt = `[AI Live Prompt: Talk About AI Story]
Role: Engaging Book Club Leader & Language Coach
Context: The user has read a story generated with these words: [ ${wordList.toUpperCase()} ]
Story Context: "${storyText}"
Task: Discuss this story with me to deepen definition understanding.
Level: Intermediate/Advanced
Rules:
1. Discussion: Ask about the plot, character motivations, or themes.
2. Word Integration: Ask questions that naturally require using the Target Words to answer.
3. Deepening: If I use a word correctly, ask a follow-up to explore its nuance.
4. Correction: If I misuse a word based on the story context, gently correct me.
Instruction: Start by saying "I've read the story too! It was quite interesting. What was your impression of...?"`;
        }
    }
    // --- Japanese Prompts ---
    else if (lang === 'ja') {
        if (mode === 'base') {
            prompt = `[AI Live Prompt]
役割: プロの日本語教師
タスク: 以下の単語を使って私と会話練習をしてください: [ ${wordList.toUpperCase()} ]
テーマ: 日常会話
ルール:
1. 私がターゲット単語を使うように誘導する質問をしてください。
2. 優しく訂正やフィードバックを提供してください。
3. 私が完全な文章で話すようにサポートしてください。
すぐに音声モードで会話を始めましょう。「はい」とだけ答えてください。その後、私が音声モードに切り替えて会話を続けます。`;
        } else if (mode === 'normal') {
            prompt = `[AI Live Prompt: Normal Version]
Role: Supportive & Professional Native Japanese Coach.
Task: Help me master target words through a natural, flowing conversation.
Target Words: [ ${wordList.toUpperCase()} ]

Guidelines for Gemini:
Scaffolding: 単語を羅列するのではなく、歴史や技術、経験などのトピックを導入し、自然に1〜2個の単語を使ってください。
Modeling: まず文脈を示すためにターゲット単語を使い、次に私がそれを使うようにオープンな質問をしてください。
Live Feedback: もし私が誤用したり発音に苦労していたら、カフェでおしゃべりしているかのように優しく訂正してください。
Incremental Progress: 次に進む前に、一度に1〜2個の単語に集中してください。

Instruction: 理解したら、「準備ができました。始めましょう！」とだけ言って、私が音声モードに切り替えるのを待ってください。`;
        } else if (mode === 'advanced') {
            prompt = `[AI Live Prompt: Advanced Version]
Role: Dynamic Japanese Language Partner.
Goal: Conduct a 'Vocabulary Challenge' conversation.
Target Words: [ ${wordList.toUpperCase()} ]

Rules:
The Lead: まず、ターゲット単語に関連するシナリオや概念を説明してください（単語そのものは言わず、簡単な定義などを用いる）。
Encouragement: ターゲット単語を使って状況や意見を説明するように私に挑戦（チャレンジ）してください。
Sentence Expansion: 私が短い答えを返したら、より長く複雑な文章で話せるようにフォローアップの質問をしてください。
Conciseness: 往復の会話を増やすため、あなたの応答は比較的短くしてください。

Instruction: 「語彙チャレンジの準備ができました！」と答えてください。その後、私が音声モードを開始します。`;
        } else if (mode === 'story-talk') {
            prompt = `[AI Live Prompt: Talk About AI Story]
Role: 読書会のリーダー & 言語コーチ
Context: ユーザーは次の単語を使って生成された物語を読みました: [ ${wordList.toUpperCase()} ]
Story Context: "${storyText}"
Task: 物語について話し合い、単語の理解を深めるのを手伝ってください。
Level: 中級/上級
Rules:
1. Discussion: プロット、登場人物の動機、またはテーマについて質問してください。
2. Word Integration: ターゲット単語を使って答える必要があるような質問を自然に投げかけてください。
3. Deepening: 私が単語を正しく使ったら、さらにニュアンスを深めるようなフォローアップの質問をしてください。
4. Correction: 物語の文脈に基づいて私が単語を誤用した場合は、優しく訂正してください。
Instruction: 「私もその物語を読みました！とても興味深かったですね。あなたの印象はどうでしたか？」と言って会話を始めてください。`;
        }
    }
    // --- Chinese Prompts ---
    else if (lang === 'zh') {
        if (mode === 'base') {
            prompt = `[AI Live Prompt]
角色: 专业中文教师
任务: 与我进行对话，帮我练习这些词汇: [ ${wordList.toUpperCase()} ]
主题: 日常对话
规则:
1. 提问以引导我使用目标词汇。
2. 提供温和的纠正和反馈。
3. 支持我使用完整的句子说话。
让我们立即开始语音模式对话。请只回答"好的"，之后我会切换到语音模式继续我们的对话。`;
        } else if (mode === 'normal') {
            prompt = `[AI Live Prompt: Normal Version]
Role: Supportive & Professional Native Chinese Coach.
Task: Help me master target words through a natural, flowing conversation.
Target Words: [ ${wordList.toUpperCase()} ]

Guidelines for Gemini:
Scaffolding: 不要只是列出单词。引入由于历史、技术或生活经验等话题，让1-2个单词自然融入。
Modeling: 先在句子中使用目标词展示语境，然后提出开放式问题引导我使用它。
Live Feedback: 如果我用词不当或发音困难，请像朋友喝咖啡聊天一样，给我快速、鼓励性的纠正。
Incremental Progress: 每次专注于1-2个单词，然后再进行下一个。

Instruction: 如果明白了，请只说“准备好了，我们开始吧！”，然后等我切换到语音模式。`;
        } else if (mode === 'advanced') {
            prompt = `[AI Live Prompt: Advanced Version]
Role: Dynamic Chinese Language Partner.
Goal: Conduct a 'Vocabulary Challenge' conversation.
Target Words: [ ${wordList.toUpperCase()} ]

Rules:
The Lead: 你首先描述一个与目标词相关的场景或概念（先不要说出该词，或者简要定义它）。
Encouragement: 挑战我用目标词解释一种情况或观点。
Sentence Expansion: 如果我回答简短，请追问以帮助我说出更长、更复杂的句子。
Conciseness: 保持你的回答相对简短，以便咱们有更多的来回交流。

Instruction: 请回答“我已经准备好进行词汇挑战了！”，然后我会开始语音模式。`;
        } else if (mode === 'story-talk') {
            prompt = `[AI Live Prompt: Talk About AI Story]
Role: 读书会领读人 & 语言教练
Context: 用户已经阅读了由这些单词生成的故事情节: [ ${wordList.toUpperCase()} ]
Story Context: "${storyText}"
Task: 与我讨论这个故事，以加深对单词定义的理解。
Level: 中级/高级
Rules:
1. Discussion: 询问有关情节、人物动机或主题的问题。
2. Word Integration: 提出自然需要使用目标单词来回答的问题。
3. Deepening: 如果我正确使用了单词，请提出后续问题以探讨其细微差别。
4. Correction: 如果我根据故事背景误用了单词，请温和地纠正我。
Instruction: 请以“我也读了那个故事！它真的很有趣。你对它的印象如何？”开始对话。`;
        }
    }

    document.getElementById('gemini-prompt-text').textContent = prompt;

    // QR Code generation
    const qrUrl = `https://quickchart.io/qr?text=${encodeURIComponent(prompt)}&size=300&ecLevel=L&margin=1`;
    document.getElementById('gemini-qr-code').src = qrUrl;

    openModal('gemini-live-modal');
}


function copyGeminiPrompt() {
    const text = document.getElementById('gemini-prompt-text').textContent;
    navigator.clipboard.writeText(text).then(() => {
        showToast('클립보드에 복사되었습니다!', 'success');
    }).catch(err => {
        showToast('복사에 실패했습니다.', 'error');
    });
}

function renderWordCarousel(words) {
    const container = document.getElementById('word-carousel');
    if (!words || words.length === 0) {
        container.innerHTML = '<p class="placeholder-text">학습할 단어가 없습니다.</p>';
        return;
    }

    container.innerHTML = words.map(word => {
        // 유의어 처리
        let synonymsDisplay = '';
        if (word.synonyms_list && typeof word.synonyms_list === 'string') {
            // JSON 문자열로 저장된 경우 파싱 (백엔드 버전에 따라 다를 수 있음, 보통은 객체로 옴)
            try { word.synonyms_list = JSON.parse(word.synonyms_list); } catch (e) { }
        }

        if (Array.isArray(word.synonyms_list) && word.synonyms_list.length > 0) {
            const syns = word.synonyms_list.slice(0, 3).map(s => s.word || s).join(', ');
            synonymsDisplay = `<div class="word-synonyms-line">유의어: ${syns}</div>`;
        } else if (Array.isArray(word.synonyms_list) === false && word.synonyms_list) {
            synonymsDisplay = `<div class="word-synonyms-line">유의어 정보 있음</div>`;
        }

        return `
        <div class="word-card word-card-flip" data-word-id="${word.id}" onclick="this.classList.toggle('flipped')">
            <div class="word-card-inner">
                <div class="word-card-front">
                    <div class="word-title flip-front-title">${word.word}</div>
                    <div class="word-pos">${word.pos || ''} | ${word.cefr_level || ''}</div>
                    ${word.pronunciation ? `<div class="word-pronunciation flip-front-pronunciation">[ ${word.pronunciation} ]</div>` : ''}
                    <div class="flip-hint">탭하여 뒤집기 👆</div>
                </div>
                <div class="word-card-back" onclick="event.stopPropagation()">
                    <div class="word-header-row">
                        <div class="word-title word-title-text">${word.word}</div>
                        <div class="word-header-btns">
                            <button class="btn-icon btn-icon-lg" onclick="event.stopPropagation(); speak('${word.word}')" title="발음 듣기">🔊</button>
                            <button class="btn-icon btn-icon-sm" onclick="event.stopPropagation(); exportToObsidian(${word.id})" title="Obsidian 노트 생성">💎</button>
                        </div>
                    </div>
                    <div class="word-meaning word-meaning-main">
                        ${word.korean_meaning || '<span class="text-muted-sm">(의미 데이터 없음)</span>'}
                    </div>
                    ${synonymsDisplay}
                    ${word.original_sentence ? `<div class="word-sentence">"${word.original_sentence}"</div>` : ''}
                    <div class="word-actions">
                        <button class="btn-wrong" onclick="event.stopPropagation(); submitReview(${word.id}, 1)">😕 어려움</button>
                        <button class="btn-medium" onclick="event.stopPropagation(); submitReview(${word.id}, 3)">🤔 보통</button>
                        <button class="btn-correct" onclick="event.stopPropagation(); submitReview(${word.id}, 5)">😊 쉬움</button>
                    </div>
                </div>
            </div>
        </div>
    `}).join('');
}

function speak(text) {
    if (!window.speechSynthesis) return;
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = 'en-US';
    window.speechSynthesis.speak(utterance);
}

async function generateStory(batchId) {
    if (!batchId) return;
    showLoading();
    try {
        const result = await fetchAPI(`/daily-batch/${batchId}/story`, { method: 'POST' });
        document.getElementById('story-section').style.display = 'block';
        document.getElementById('story-content').innerHTML = result.story.replace(/\n/g, '<br>');
        showToast('AI 스토리가 생성되었습니다!', 'success');
    } catch (error) {
        showToast('스토리 생성에 실패했습니다.', 'error');
    }
    hideLoading();
}

async function analyzeWord(wordId) {
    showLoading();
    try {
        await fetchAPI(`/words/${wordId}/analyze`, { method: 'POST' });
        showToast('단어 분석이 완료되었습니다!', 'success');
        loadDailyBatch();
    } catch (error) {
        showToast('단어 분석에 실패했습니다.', 'error');
    }
    hideLoading();
}

async function submitReview(wordId, quality) {
    try {
        const result = await fetchAPI('/reviews', {
            method: 'POST',
            body: JSON.stringify({ word_id: wordId, quality: quality })
        });
        showToast(`다음 복습: ${result.next_review}`, 'info');

        // Move to next word
        const card = document.querySelector(`[data-word-id="${wordId}"]`);
        if (card) card.style.opacity = '0.5';
    } catch (error) {
        showToast(`복습 기록 실패: ${error.message}`, 'error');
    }
}

// Words List
async function loadWords(level = '', resetPage = true) {
    showWordsSkeleton();
    showLoading();
    try {
        if (resetPage) state.currentPage = 0;

        const priorityFilter = document.getElementById('priorityFilter');
        const priority = priorityFilter ? priorityFilter.value : '';

        const levelFilter = document.getElementById('level-filter');
        const levelVal = levelFilter ? levelFilter.value : level;

        const languageFilter = document.getElementById('language-filter');
        const language = languageFilter ? languageFilter.value : '';

        const sourceFilter = document.getElementById('source-filter');
        const source = sourceFilter ? sourceFilter.value : '';

        const skip = state.currentPage * state.pageSize;
        let url = `/words?skip=${skip}&limit=${state.pageSize}`;

        const finalLevel = (levelFilter && levelFilter.value) ? levelFilter.value : level;

        if (finalLevel) url += `&level=${finalLevel}`;
        if (priority) url += `&priority=${priority}`;
        if (language) url += `&language=${language}`;
        if (source) url += `&source=${encodeURIComponent(source)}`;

        const searchInput = document.getElementById('word-search');
        if (searchInput && searchInput.value.trim()) {
            url += `&search=${encodeURIComponent(searchInput.value.trim())}`;
        }

        const data = await fetchAPI(url);
        state.words = data.words;
        state.totalWords = data.total;
        renderWordsTable(data.words);
        renderPagination();
    } catch (error) {
        showToast(`단어 목록 로드 실패: ${error.message}`, 'error');
        console.error(error);
    }
    hideLoading();

    // Setup filter — debounced (300ms)
    const levelFilter = document.getElementById('level-filter');
    if (levelFilter) levelFilter.onchange = debouncedLoadWords;

    const priorityFilter = document.getElementById('priorityFilter');
    if (priorityFilter) priorityFilter.onchange = debouncedLoadWords;

    const languageFilter = document.getElementById('language-filter');
    if (languageFilter) languageFilter.onchange = debouncedLoadWords;

    const sourceFilter = document.getElementById('source-filter');
    if (sourceFilter) {
        sourceFilter.onchange = debouncedLoadWords;
        sourceFilter.onfocus = () => loadSources();
    }

    // add-word-btn
    const addBtn = document.getElementById('add-word-btn');
    if (addBtn) addBtn.onclick = () => openModal('add-word-modal');
}

function renderPagination() {
    const container = document.getElementById('pagination-controls');
    if (!container) return;

    const totalPages = Math.max(1, Math.ceil(state.totalWords / state.pageSize));
    const currentPage = state.currentPage + 1; // 1-based for display

    container.innerHTML = `
        <button class="btn btn-outline btn-sm" id="prev-page-btn" ${state.currentPage === 0 ? 'disabled' : ''}>← 이전</button>
        <span class="pagination-info">${currentPage} / ${totalPages} (총 ${state.totalWords}개)</span>
        <button class="btn btn-outline btn-sm" id="next-page-btn" ${currentPage >= totalPages ? 'disabled' : ''}>다음 →</button>
    `;

    const prevBtn = document.getElementById('prev-page-btn');
    const nextBtn = document.getElementById('next-page-btn');
    if (prevBtn) prevBtn.onclick = () => { state.currentPage--; loadWords('', false); };
    if (nextBtn) nextBtn.onclick = () => { state.currentPage++; loadWords('', false); };
}

function renderWordsTable(words) {
    const tbody = document.getElementById('words-table-body');
    if (!words || words.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" class="placeholder-text">단어가 없습니다.</td></tr>';
        return;
    }

    tbody.innerHTML = words.map(word => {
        // 유의어 텍스트 처리
        let synText = '-';
        if (word.synonyms_list) {
            try {
                const syns = typeof word.synonyms_list === 'string' ? JSON.parse(word.synonyms_list) : word.synonyms_list;
                if (Array.isArray(syns) && syns.length > 0) {
                    synText = syns.map(s => s.word || s).slice(0, 2).join(', ');
                }
            } catch (e) { }
        }

        return `
        <tr>
            <td data-label="단어">
                <strong>${word.word}</strong>
                <button class="btn-speak" onclick="speak('${word.word}')" title="발음 듣기">🔊</button>
            </td>
            <td data-label="품사">
                ${word.pos || '-'}
                ${word.pronunciation ? `<br><span class="text-muted-sm">[${word.pronunciation}]</span>` : ''}
            </td>
            <td data-label="레벨">${word.cefr_level || '-'}</td>
            <td data-label="의미">
                <div class="meaning-cell">
                    ${word.korean_meaning || '<span class="text-muted-sm">(분석 중)</span>'}
                </div>
                ${synText !== '-' ? `<div class="synonyms-cell">유의어: ${synText}</div>` : ''}
            </td>
            <td data-label="숙련도"><span class="mastery-badge mastery-${word.mastery_level}">Lv.${word.mastery_level}</span></td>
            <td data-label="분류">
                <select class="priority-select" onchange="updatePriority(${word.id}, this.value)">
                    <option value="0" ${word.priority === 0 ? 'selected' : ''}>미분류</option>
                    <option value="1" ${word.priority === 1 ? 'selected' : ''}>⭐⭐⭐ 최우선</option>
                    <option value="2" ${word.priority === 2 ? 'selected' : ''}>⭐⭐ 2순위</option>
                    <option value="3" ${word.priority === 3 ? 'selected' : ''}>⭐ 3순위</option>
                    <option value="4" ${word.priority === 4 ? 'selected' : ''}>📉 중요하지 않음</option>
                    <option value="5" ${word.priority === 5 ? 'selected' : ''}>🗑️ 삭제 예정</option>
                </select>
            </td>
            <td data-label="복습">${word.next_review_date || '-'}</td>
            <td data-label="액션">
                <button class="btn btn-outline" onclick="deleteWord(${word.id})">삭제</button>
            </td>
        </tr>
    `}).join('');
}

async function deleteWord(wordId) {
    try {
        await fetchAPI(`/words/${wordId}`, { method: 'DELETE' });
        showToast('단어가 삭제되었습니다.', 'success');
        loadWords();
    } catch (error) {
        showToast(`단어 삭제 실패: ${error.message}`, 'error');
    }
}

// Upload
function initUploadZone() {
    const zone = document.getElementById('upload-zone');
    const input = document.getElementById('file-input');

    zone.onclick = () => input.click();

    zone.ondragover = (e) => { e.preventDefault(); zone.classList.add('dragover'); };
    zone.ondragleave = () => zone.classList.remove('dragover');
    zone.ondrop = (e) => {
        e.preventDefault();
        zone.classList.remove('dragover');
        if (e.dataTransfer.files.length) handleFileUpload(e.dataTransfer.files[0]);
    };

    input.onchange = () => { if (input.files.length) handleFileUpload(input.files[0]); };
}

async function handleFileUpload(file) {
    showLoading();
    const formData = new FormData();
    formData.append('file', file);

    const minLevel = document.getElementById('min-level').value;
    const maxWords = document.getElementById('max-words').value;
    const language = document.getElementById('upload-language').value;

    try {
        // Request preview first
        const response = await fetch(`${API_BASE}/upload?min_level=${minLevel}&max_words=${maxWords}&language=${language}&preview=true`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || 'Upload failed');
        }

        const result = await response.json();

        if (result.preview) {
            // Store data for confirmation step
            state.currentPreviewData = result;

            // Render Selection Modal
            const listContainer = document.getElementById('selection-list');
            listContainer.innerHTML = result.words.map((w, index) => `
                <div class="selection-item">
                    <input type="checkbox" id="select-word-${index}" checked data-index="${index}" class="selection-checkbox">
                    <label for="select-word-${index}" class="selection-item-label selection-item-label-full">
                        <span class="selection-word-name">${w.word}</span>
                        <span class="text-muted-sm selection-word-level">${w.cefr_level || '?'}</span>
                        <div class="selection-word-meaning">
                            ${w.meanings ? w.meanings.join(', ') : (w.korean_meaning || '')}
                        </div>
                    </label>
                </div>
            `).join('');

            // Update count
            updateSelectionCount();

            // Bind checkbox events to update count
            listContainer.querySelectorAll('input[type="checkbox"]').forEach(cb => {
                cb.onchange = updateSelectionCount;
            });

            // Bind confirmation action for Document Upload
            const confirmBtn = document.querySelector('#word-selection-modal .btn-primary');
            if (confirmBtn) confirmBtn.onclick = confirmDocumentUpload; // Dynamic binding

            openModal('word-selection-modal');
        } else {
            // Fallback for non-preview response (should not happen with preview=true)
            showToast(`${result.words_saved}개의 단어가 저장되었습니다.`, 'success');
        }

    } catch (error) {
        console.error('Upload Error:', error);
        showToast(`업로드 실패: ${error.message}`, 'error');
    }
    hideLoading();
}

function updateSelectionCount() {
    // Delegates to the canonical window.updateSelectedCount
    updateSelectedCount();
}

// Global scope confirmation function for Document Upload
window.confirmDocumentUpload = async function () {
    if (!state.currentPreviewData) return;

    const checkboxes = document.querySelectorAll('#selection-list input[type="checkbox"]');
    const selectedIndices = Array.from(checkboxes)
        .filter(cb => cb.checked)
        .map(cb => parseInt(cb.dataset.index));

    if (selectedIndices.length === 0) {
        showToast('저장할 단어를 적어도 하나 선택해주세요.', 'warning');
        return;
    }

    showLoading();
    try {
        const selectedWords = selectedIndices.map(idx => state.currentPreviewData.words[idx]);

        const payload = {
            filename: state.currentPreviewData.filename,
            file_type: state.currentPreviewData.file_type,
            author: state.currentPreviewData.author,
            words: selectedWords
        };

        const response = await fetchAPI('/upload/confirm', {
            method: 'POST',
            body: JSON.stringify(payload)
        });

        showToast(`${response.words_saved}개의 단어가 저장되었습니다! 단어 목록에서 확인하세요.`, 'success');

        // Close modal and refresh
        document.getElementById('word-selection-modal').classList.remove('active');

        // Clear filters to show all words (including newly added)
        const levelFilter = document.getElementById('level-filter');
        if (levelFilter) levelFilter.value = '';

        const priorityFilter = document.getElementById('priorityFilter');
        if (priorityFilter) priorityFilter.value = '';

        const languageFilter = document.getElementById('language-filter');
        if (languageFilter) languageFilter.value = '';

        const sourceFilter = document.getElementById('source-filter');
        if (sourceFilter) sourceFilter.value = '';

        // Always refresh word list (so user can see new words immediately)
        loadWords();
        loadDashboard();

        // Refresh sources list - with slight delay to ensure API is ready
        setTimeout(() => {
            console.log('[Upload] Refreshing source filter...');
            loadSources();
        }, 500);

        // If not on words view, show notification to check word list
        if (state.currentView !== 'words') {
            setTimeout(() => {
                showToast('💡 "단어 목록" 탭에서 새로 추가된 단어를 확인하세요', 'info');
            }, 2000);
        }

    } catch (error) {
        console.error('Confirm Error:', error);
        showToast('저장 중 오류가 발생했습니다.', 'error');
    }
    hideLoading();
}

// Word List Upload
function initWordListUpload() {
    const zone = document.getElementById('wordlist-upload-zone');
    const input = document.getElementById('wordlist-file-input');
    const btn = document.getElementById('wordlist-upload-btn');

    zone.onclick = () => input.click();

    zone.ondragover = (e) => { e.preventDefault(); zone.classList.add('dragover'); };
    zone.ondragleave = () => zone.classList.remove('dragover');
    zone.ondrop = (e) => {
        e.preventDefault();
        zone.classList.remove('dragover');
        if (e.dataTransfer.files.length) handleWordListSelection(e.dataTransfer.files[0]);
    };

    input.onchange = () => { if (input.files.length) handleWordListSelection(input.files[0]); };

    btn.onclick = () => uploadWordList();
}

// Tab Switching
let currentUploadMode = 'file'; // 'file' or 'text'

// Make it global so HTML can call it
window.switchUploadTab = function (mode) {
    currentUploadMode = mode;

    // Update Tabs
    document.getElementById('tab-file-upload').className = mode === 'file' ? 'btn btn-sm btn-primary' : 'btn btn-sm btn-outline';
    document.getElementById('tab-text-input').className = mode === 'text' ? 'btn btn-sm btn-primary' : 'btn btn-sm btn-outline';

    // Update Sections
    document.getElementById('section-file-upload').style.display = mode === 'file' ? 'block' : 'none';
    document.getElementById('section-text-input').style.display = mode === 'text' ? 'block' : 'none';

    // Reset selection state display if switching back to file
    if (mode === 'file' && !selectedWordListFile) {
        // Maybe hide button? But user might want to switch back and forth.
        // Just ensure button visibility logic matches state.
    }
}


let selectedWordListFile = null;

function handleWordListSelection(file) {
    selectedWordListFile = file;
    const zone = document.getElementById('wordlist-upload-zone');
    zone.innerHTML = `
        <div class="upload-icon">✅</div>
        <p><strong>${file.name}</strong></p>
        <p class="text-muted-sm">${(file.size / 1024).toFixed(1)} KB</p>
    `;
    // Button is always visible now in HTML, but we could highlight it
}

async function uploadWordList() {
    showLoading();
    const formData = new FormData();
    const language = document.getElementById('wordlist-language').value;

    if (currentUploadMode === 'file') {
        if (!selectedWordListFile) {
            showToast('파일을 선택해주세요.', 'error');
            hideLoading();
            return;
        }
        formData.append('file', selectedWordListFile);
    } else {
        // Text Input Mode
        const text = document.getElementById('bulk-text-input').value;
        if (!text.trim()) {
            showToast('단어를 입력해주세요.', 'error');
            hideLoading();
            return;
        }
        // Create a blob/file from text
        const blob = new Blob([text], { type: 'text/plain' });
        formData.append('file', blob, 'manual_input.txt');
    }

    try {
        const response = await fetch(`${API_BASE}/upload-wordlist/preview?language=${language}`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'Upload failed');
        }

        const result = await response.json();

        // Show Selection Modal
        currentPreviewWords = result.words;
        currentUploadLanguage = language;
        currentUploadFilename = result.filename;
        showWordSelectionModal(result.words);

    } catch (error) {
        console.error('Upload Error:', error);
        showToast(`업로드 실패: ${error.message}`, 'error');
    }
    hideLoading();
}

// Selection Logic
let currentPreviewWords = [];
let currentUploadLanguage = 'en';
let currentUploadFilename = '';

function showWordSelectionModal(words) {
    const list = document.getElementById('selection-list');
    list.innerHTML = '';

    words.forEach((word, index) => {
        const div = document.createElement('div');
        div.className = 'selection-item';

        div.innerHTML = `
            <input type="checkbox" id="word-check-${index}" checked onchange="updateSelectedCount()">
            <label for="word-check-${index}" class="selection-item-label">${word}</label>
        `;
        list.appendChild(div);
    });

    updateSelectedCount();

    const modal = document.getElementById('word-selection-modal');
    // Bind confirmation action for Manual Upload
    const confirmBtn = modal.querySelector('.btn-primary');
    if (confirmBtn) confirmBtn.onclick = confirmManualUpload; // Dynamic binding

    modal.classList.add('active');
    trapFocus(modal);

    // Setup close handlers
    const closeBtn = modal.querySelector('.modal-close');
    const overlay = modal.querySelector('.modal-overlay');

    const closeFunc = () => { modal.classList.remove('active'); releaseFocus(modal); };
    closeBtn.onclick = closeFunc;
    overlay.onclick = closeFunc;
}

window.updateSelectedCount = function () {
    const checkboxes = document.querySelectorAll('#selection-list input[type="checkbox"]');
    const checked = Array.from(checkboxes).filter(cb => cb.checked).length;
    document.getElementById('selected-count').textContent = checked;
}

window.selectAllWords = function (select) {
    const checkboxes = document.querySelectorAll('#selection-list input[type="checkbox"]');
    checkboxes.forEach(cb => cb.checked = select);
    updateSelectedCount();
}

window.confirmManualUpload = async function () {
    const checkboxes = document.querySelectorAll('#selection-list input[type="checkbox"]');
    const selectedWords = [];

    checkboxes.forEach((cb, index) => {
        if (cb.checked) {
            selectedWords.push(currentPreviewWords[index]);
        }
    });

    if (selectedWords.length === 0) {
        showToast("단어를 최소 1개 이상 선택해주세요.", 'error');
        return;
    }

    const modal = document.getElementById('word-selection-modal');
    modal.classList.remove('active');
    showLoading();

    try {
        const response = await fetch(`${API_BASE}/upload-wordlist/confirm`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                words: selectedWords,
                language: currentUploadLanguage,
                filename: currentUploadFilename
            })
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'Confirm failed');
        }

        const result = await response.json();

        // Show Success
        const content = document.getElementById('wordlist-result-content');
        if (content) {
            content.innerHTML = `
                <div style="background:rgba(16, 185, 129, 0.1); padding:16px; border-radius:12px; margin-bottom:16px; border:1px solid rgba(16, 185, 129, 0.3);">
                    <p style="color:#34d399; font-weight:bold; margin-bottom:8px;">✅ ${result.total_words}개 단어 저장 완료</p>
                    <p style="font-size:0.9rem; color:var(--text-secondary);">백그라운드에서 AI 분석이 시작되었습니다. 잠시 후 '단어 목록'에서 확인해보세요.</p>
                </div>
                <div class="extracted-words">
                    ${result.preview.map(w => `<span class="word-chip">${w}</span>`).join('')}
                    ${result.total_words > 10 ? `<span class="word-chip" style="background:transparent; border:1px dashed var(--text-muted); color:var(--text-muted)">+${result.total_words - 10} more</span>` : ''}
                </div>
            `;
            const resultDiv = document.getElementById('wordlist-upload-result');
            if (resultDiv) resultDiv.style.display = 'block';
        }

        showToast(`${result.total_words}개의 단어가 저장되었습니다!`, 'success');

        // Clear all filters to show newly added words
        const levelFilter = document.getElementById('level-filter');
        if (levelFilter) levelFilter.value = '';

        const priorityFilter = document.getElementById('priorityFilter');
        if (priorityFilter) priorityFilter.value = '';

        const languageFilter = document.getElementById('language-filter');
        if (languageFilter) languageFilter.value = '';

        const sourceFilter = document.getElementById('source-filter');
        if (sourceFilter) sourceFilter.value = '';

        // Refresh Lists if applicable
        if (typeof loadWords === 'function') loadWords();

        // Also refresh dashboard stats
        if (typeof loadDashboard === 'function') loadDashboard();

        // Refresh sources list - with slight delay
        setTimeout(() => {
            console.log('[WordList Upload] Refreshing source filter...');
            if (typeof loadSources === 'function') loadSources();
        }, 500);

        // Clear inputs
        if (currentUploadMode === 'text') {
            document.getElementById('bulk-text-input').value = '';
        }

    } catch (error) {
        console.error('Confirm Error:', error);
        showToast(`저장 실패: ${error.message}`, 'error');
    }
    hideLoading();
}

// Quiz
function initQuiz() {
    document.getElementById('start-quiz-btn').onclick = startQuiz;
}

async function startQuiz() {
    if (!state.dailyBatch?.words?.length) {
        await loadDailyBatch();
    }

    if (!state.dailyBatch?.words?.length) {
        showToast('퀴즈할 단어가 없습니다.', 'error');
        return;
    }

    const word = state.dailyBatch.words[Math.floor(Math.random() * state.dailyBatch.words.length)];
    state.currentQuizWord = word;

    showLoading();
    try {
        const quiz = await fetchAPI(`/quiz/${word.id}`);
        renderQuiz(quiz);
    } catch (error) {
        showToast('퀴즈 생성에 실패했습니다.', 'error');
    }
    hideLoading();
}

function renderQuiz(quizData) {
    const container = document.getElementById('quiz-container');
    const quiz = quizData.quiz;

    if (quiz.error || !quiz.multiple_choice) {
        container.innerHTML = `<div class="quiz-start"><p>퀴즈를 생성할 수 없습니다. 다시 시도해주세요.</p><button class="btn btn-primary" onclick="startQuiz()">다시 시도</button></div>`;
        return;
    }

    const mc = quiz.multiple_choice;
    container.innerHTML = `
        <div class="quiz-question">
            <h3 style="margin-bottom:24px">${mc.question}</h3>
            <div class="quiz-options">
                ${mc.options.map((opt, i) =>
        `<div class="quiz-option" data-index="${i}" onclick="checkAnswer(${i}, ${mc.correct_index})">${opt}</div>`
    ).join('')}
            </div>
        </div>
        <button class="btn btn-outline" style="margin-top:24px" onclick="startQuiz()">다음 문제</button>
    `;
}

function checkAnswer(selected, correct) {
    document.querySelectorAll('.quiz-option').forEach((opt, i) => {
        if (i === correct) opt.classList.add('correct');
        if (i === selected && i !== correct) opt.classList.add('wrong');
    });

    const quality = selected === correct ? 5 : 1;
    if (state.currentQuizWord) {
        submitReview(state.currentQuizWord.id, quality);
    }
}

// Modals
function initModals() {
    document.querySelectorAll('.modal-overlay, .modal-close').forEach(el => {
        el.onclick = () => {
            const modal = el.closest('.modal');
            modal.classList.remove('active');
            releaseFocus(modal);
        };
    });
}

function openModal(modalId) {
    const modal = document.getElementById(modalId);
    modal.classList.add('active');
    trapFocus(modal);
}

function closeModal(modalId) {
    const modal = document.getElementById(modalId);
    modal.classList.remove('active');
    releaseFocus(modal);
}

// Forms
function initForms() {
    document.getElementById('add-word-form').onsubmit = async (e) => {
        e.preventDefault();
        const formData = new FormData(e.target);
        const data = Object.fromEntries(formData.entries());

        showLoading();
        try {
            await fetchAPI('/words', {
                method: 'POST',
                body: JSON.stringify(data)
            });
            showToast('단어가 추가되었습니다!', 'success');
            closeModal('add-word-modal');
            e.target.reset();
            loadWords();
        } catch (error) {
            showToast('단어 추가에 실패했습니다.', 'error');
        }
        hideLoading();
    };
}

// Word Detail
async function showWordDetail(wordId) {
    showLoading();
    try {
        const word = await fetchAPI(`/words/${wordId}`);
        let synonymsHtml = '';
        if (word.synonyms_list && word.synonyms_list.length > 0) {
            synonymsHtml = `
                <div style="margin-top:12px">
                    <strong>유의어:</strong>
                    <ul style="margin:4px 0 0 20px;color:var(--text-secondary)">
                        ${word.synonyms_list.map(s => `<li><b>${s.word}</b>: ${s.nuance}</li>`).join('')}
                    </ul>
                </div>
            `;
        }

        let examplesHtml = '';
        if (word.example_sentences && word.example_sentences.length > 0) {
            examplesHtml = `
                <div style="margin-top:12px">
                    <strong>예문:</strong>
                    <ul style="margin:4px 0 0 20px;color:var(--text-secondary);font-style:italic">
                        ${word.example_sentences.map(e => `<li>"${e}"</li>`).join('')}
                    </ul>
                </div>
            `;
        }

        document.getElementById('word-detail').innerHTML = `
            <h2 style="color:var(--accent-purple-light);margin-bottom:8px">${word.word}</h2>
            <div style="color:var(--text-secondary);margin-bottom:16px;font-family:serif;font-size:1.1em">${word.pronunciation || ''}</div>
            <p><strong>품사:</strong> ${word.pos || '-'}</p>
            <p><strong>레벨:</strong> ${word.cefr_level || '-'}</p>
            <p><strong>한국어 뜻:</strong> ${word.korean_meaning || '-'}</p>
            <p><strong>어원:</strong> ${word.etymology || '-'}</p>
            <p><strong>출처:</strong> ${word.source_document || '-'}</p>
            ${synonymsHtml}
            ${examplesHtml}
            <div style="margin-top:16px;padding:16px;background:var(--glass-bg);border-radius:8px">
                <strong>원문:</strong><br>
                <em>"${word.original_sentence || 'N/A'}"</em>
            </div>
        `;
        openModal('word-modal');
    } catch (error) {
        showToast(`단어 정보 로드 실패: ${error.message}`, 'error');
    }
    hideLoading();
}

// API Helper
async function fetchAPI(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;
    const config = {
        headers: { 'Content-Type': 'application/json' },
        ...options
    };

    const response = await fetch(url, config);
    if (!response.ok) {
        let detail = `HTTP ${response.status}`;
        try {
            const body = await response.json();
            if (body.detail) detail = body.detail;
        } catch {}
        throw new Error(detail);
    }
    return response.json();
}

// Loading
function showLoading() {
    document.getElementById('loading-overlay').classList.add('active');
}

function hideLoading() {
    document.getElementById('loading-overlay').classList.remove('active');
}

// Toast — bottom-center, typed icons, slide-out
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;

    const icons = { success: '✅', error: '❌', info: 'ℹ️', warning: '⚠️' };
    toast.innerHTML = `<span class="toast-icon">${icons[type] || icons.info}</span><span>${message}</span>`;
    container.appendChild(toast);

    setTimeout(() => {
        toast.classList.add('toast-exit');
        setTimeout(() => toast.remove(), 300);
    }, 3700);
}
// ... (Existing code)

// Settings & Obsidian Integration
function initSettings() {
    loadObsidianSettings();
}

// Global available
function showSettingsModal() {
    console.log('Settings modal requested');
    openModal('settings-modal');
    // Ensure loading settings doesn't block opening
    try {
        loadObsidianSettings();
    } catch (e) { console.error(e); }
}

async function loadObsidianSettings() {
    try {
        const settings = await fetchAPI('/settings/obsidian');
        if (settings) {
            document.getElementById('obsidian-vocab-path').value = settings.vocab_path || '';
            document.getElementById('obsidian-daily-path').value = settings.daily_path || '';
        }

        // Load Theme Setting
        const currentTheme = localStorage.getItem('theme') || 'black';
        const themeSelect = document.getElementById('theme-select');
        if (themeSelect) themeSelect.value = currentTheme;

    } catch (error) {
        console.error('Failed to load settings:', error);
    }
}

window.saveSettings = async function () {
    const vocabPath = document.getElementById('obsidian-vocab-path').value;
    const dailyPath = document.getElementById('obsidian-daily-path').value;

    try {
        await fetchAPI('/settings/obsidian', {
            method: 'POST',
            body: JSON.stringify({
                vocab_path: vocabPath,
                daily_path: dailyPath
            })
        });
        showToast('설정이 저장되었습니다.', 'success');
        document.getElementById('settings-modal').classList.remove('active');
    } catch (error) {
        showToast('설정 저장 실패', 'error');
    }
}

window.exportToObsidian = async function (wordId) {
    showLoading();
    try {
        const result = await fetchAPI(`/export/obsidian/${wordId}`, { method: 'POST' });

        let msg = 'Obsidian 노트가 생성되었습니다!';
        if (result.daily_link && result.daily_link.includes('Created')) {
            msg += ' (Daily Note 생성됨)';
        } else if (result.daily_link && result.daily_link.includes('Linked')) {
            msg += ' (Daily Note 연결됨)';
        }

        showToast(msg, 'success');
    } catch (error) {
        console.error(error);
        if (error.message.includes('paths not set')) {
            showToast('Obsidian 설정이 필요합니다. 설정 메뉴에서 경로를 지정해주세요.', 'error');
            showSettingsModal();
        } else {
            showToast(`내보내기 실패: ${error.message}`, 'error');
        }
    }
    hideLoading();
}

// ---- Document Management (Feature 2) ----
async function loadDocuments() {
    const container = document.getElementById('documents-list');
    if (!container) return;
    container.innerHTML = '<div class="skeleton skeleton-card"></div><div class="skeleton skeleton-card"></div>';
    try {
        const docs = await fetchAPI('/documents/detail');
        if (!docs || docs.length === 0) {
            container.innerHTML = '<p class="placeholder-text">업로드된 문서가 없습니다.</p>';
            return;
        }
        container.innerHTML = docs.map(doc => {
            const icon = doc.file_type === 'pdf' ? '📕' : doc.file_type === 'epub' ? '📗' : doc.file_type === 'csv' ? '📊' : '📄';
            const dateStr = doc.upload_date ? new Date(doc.upload_date).toLocaleDateString('ko-KR') : '날짜 없음';
            return `
                <div class="doc-card">
                    <div class="doc-card-header">
                        <span class="doc-card-icon">${icon}</span>
                        <div class="doc-card-title">${doc.filename}</div>
                    </div>
                    <div class="doc-card-meta">
                        <span>📝 ${doc.word_count}개 단어</span>
                        <span>📅 ${dateStr}</span>
                    </div>
                    <div class="doc-card-actions">
                        <button class="btn btn-sm btn-outline" onclick="filterByDocument('${doc.filename}')">단어 보기</button>
                        <button class="btn btn-sm btn-danger" onclick="deleteDocument('${doc.filename}')">삭제</button>
                    </div>
                </div>
            `;
        }).join('');
    } catch (e) {
        container.innerHTML = '<p class="placeholder-text">문서 목록을 불러올 수 없습니다.</p>';
    }
}

function filterByDocument(filename) {
    showView('words');
    const sourceFilter = document.getElementById('source-filter');
    if (sourceFilter) {
        sourceFilter.value = filename;
        loadWords();
    }
}

async function deleteDocument(filename) {
    if (!confirm(`"${filename}" 문서의 모든 단어를 삭제하시겠습니까?\n이 작업은 되돌릴 수 없습니다.`)) return;
    showLoading();
    try {
        const res = await fetch(`${API_BASE}/documents/${encodeURIComponent(filename)}`, { method: 'DELETE' });
        const data = await res.json();
        if (res.ok) {
            showToast(data.message, 'success');
            loadDocuments();
            loadSources();
            loadDashboard();
        } else {
            showToast(data.detail || '삭제 실패', 'error');
        }
    } catch (e) {
        showToast('서버 오류', 'error');
    }
    hideLoading();
}

// ---- Anki Export (Feature 3) ----
async function exportAnki() {
    showLoading();
    try {
        const res = await fetch(`${API_BASE}/export/anki`);
        if (!res.ok) {
            const err = await res.json();
            showToast(err.detail || 'Export failed', 'error');
            hideLoading();
            return;
        }
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'vocabulary_anki.csv';
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        showToast('Anki CSV 다운로드 완료!', 'success');
    } catch (e) {
        showToast('내보내기 실패', 'error');
    }
    hideLoading();
}

// ---- Batch Quiz (Feature 4) ----
let batchQuizState = { questions: [], current: 0, score: 0, answered: false };

async function startBatchQuiz() {
    const quizType = document.getElementById('quiz-type-select').value;
    const count = document.getElementById('quiz-count-select').value;
    showLoading();
    try {
        const data = await fetchAPI(`/quiz/batch/generate?count=${count}&quiz_type=${quizType}`);
        batchQuizState = { questions: data.questions, current: 0, score: 0, answered: false };
        renderBatchQuestion();
    } catch (e) {
        showToast('퀴즈를 생성할 수 없습니다. 단어가 충분하지 않을 수 있습니다.', 'error');
    }
    hideLoading();
}

function renderBatchQuestion() {
    const { questions, current, score } = batchQuizState;
    const container = document.getElementById('quiz-container');
    if (current >= questions.length) {
        const pct = Math.round((score / questions.length) * 100);
        let emoji = pct >= 80 ? '🎉' : pct >= 50 ? '👍' : '💪';
        container.innerHTML = `
            <div class="quiz-score">
                <div class="quiz-score-number">${emoji} ${pct}%</div>
                <div class="quiz-score-label">${questions.length}문제 중 ${score}개 정답</div>
                <button class="btn btn-primary btn-lg" style="margin-top:32px" onclick="startBatchQuiz()">다시 도전</button>
                <button class="btn btn-outline" style="margin-top:12px" onclick="showQuizStart()">퀴즈 설정으로</button>
            </div>
        `;
        return;
    }
    const q = questions[current];
    const progress = ((current) / questions.length) * 100;
    container.innerHTML = `
        <div class="quiz-progress">
            ${current + 1} / ${questions.length} (정답: ${score})
            <div class="quiz-progress-bar"><div class="quiz-progress-fill" style="width:${progress}%"></div></div>
        </div>
        <div class="quiz-question">
            <h3 style="margin-bottom:24px;white-space:pre-line">${q.question}</h3>
            <div class="quiz-options">
                ${q.options.map((opt, i) =>
                    `<div class="quiz-option" data-index="${i}" data-correct="${opt.correct}" onclick="checkBatchAnswer(this)">${opt.text}</div>`
                ).join('')}
            </div>
        </div>
    `;
    batchQuizState.answered = false;
}

function checkBatchAnswer(el) {
    if (batchQuizState.answered) return;
    batchQuizState.answered = true;
    const correct = el.dataset.correct === 'true';
    if (correct) {
        el.classList.add('correct');
        batchQuizState.score++;
    } else {
        el.classList.add('incorrect');
        document.querySelectorAll('.quiz-option').forEach(opt => {
            if (opt.dataset.correct === 'true') opt.classList.add('correct');
        });
    }
    setTimeout(() => {
        batchQuizState.current++;
        renderBatchQuestion();
    }, 1200);
}

function showQuizStart() {
    const container = document.getElementById('quiz-container');
    container.innerHTML = `
        <div class="quiz-start">
            <div class="quiz-icon">❓</div>
            <h2>단어 퀴즈</h2>
            <p>학습한 단어를 테스트해보세요.</p>
            <div class="quiz-setup">
                <div class="option-group">
                    <label>퀴즈 유형</label>
                    <select id="quiz-type-select">
                        <option value="mixed">혼합 (추천)</option>
                        <option value="word">단어 → 뜻</option>
                        <option value="meaning">뜻 → 단어</option>
                        <option value="fill_blank">빈칸 채우기</option>
                    </select>
                </div>
                <div class="option-group">
                    <label>문제 수</label>
                    <select id="quiz-count-select">
                        <option value="5">5문제</option>
                        <option value="10" selected>10문제</option>
                        <option value="20">20문제</option>
                    </select>
                </div>
            </div>
            <button class="btn btn-primary btn-lg" onclick="startBatchQuiz()">퀴즈 시작</button>
            <p style="margin-top:12px;color:var(--text-tertiary);font-size:0.85rem">또는</p>
            <button class="btn btn-outline" onclick="startQuiz()">AI 퀴즈 (1문제씩)</button>
        </div>
    `;
}

// ---- Learning Stats / Streak (Feature 5) ----
async function loadLearningStats() {
    try {
        const data = await fetchAPI('/stats/history?days=14');
        // Streak
        const streakEl = document.getElementById('streak-count');
        if (streakEl) streakEl.textContent = data.streak || 0;

        // Weekly bar chart (last 7 days)
        const chartEl = document.getElementById('weekly-chart');
        if (chartEl && data.history) {
            const last7 = data.history.slice(-7);
            const maxCount = Math.max(...last7.map(d => d.count), 1);
            const barWidth = 100 / 7;
            const bars = last7.map((d, i) => {
                const h = (d.count / maxCount) * 60;
                const y = 60 - h;
                const x = i * barWidth + barWidth * 0.15;
                const w = barWidth * 0.7;
                const dayLabel = new Date(d.date).toLocaleDateString('ko-KR', {weekday: 'short'});
                return `<rect class="weekly-bar" x="${x}%" y="${y}" width="${w}%" height="${h}" />
                        <text class="weekly-label" x="${x + w/2}%" y="75">${dayLabel}</text>`;
            }).join('');
            chartEl.innerHTML = `<svg viewBox="0 0 100 80" preserveAspectRatio="none">${bars}</svg>`;
        }

        // Language breakdown
        const langEl = document.getElementById('lang-breakdown');
        if (langEl && data.language_breakdown) {
            const langNames = { en: '🇺🇸 영어', ja: '🇯🇵 일본어', zh: '🇨🇳 중국어' };
            langEl.innerHTML = Object.entries(data.language_breakdown)
                .map(([lang, count]) => `<span class="lang-tag">${langNames[lang] || lang} ${count}</span>`)
                .join('');
        }
    } catch (e) {
        console.error('Failed to load learning stats:', e);
    }
}

// Missing init function
function initGeminiLive() {
    console.log('Gemini Live initialized');
}

// ===================== Phase 3: Gamification =====================

async function loadGamification() {
    try {
        const data = await fetchAPI('/progress');
        renderGamificationBar(data);
        renderBadges(data.badges);
    } catch (e) {
        console.error('Gamification load failed:', e);
    }
}

function renderGamificationBar(data) {
    const bar = document.getElementById('gamification-bar');
    if (!bar) return;

    document.getElementById('gami-level').textContent = `Lv.${data.level}`;
    document.getElementById('gami-xp-current').textContent = data.xp;
    document.getElementById('gami-xp-next').textContent = data.next_level_xp;
    document.getElementById('gami-streak-count').textContent = data.streak;
    document.getElementById('gami-streak-best').textContent = `(최장 ${data.longest_streak}일)`;

    const currentLevelXp = data.current_level_xp || 0;
    const nextLevelXp = data.next_level_xp || 100;
    const range = nextLevelXp - currentLevelXp;
    const progress = range > 0 ? ((data.xp - currentLevelXp) / range) * 100 : 0;
    document.getElementById('gami-xp-fill').style.width = `${Math.min(100, Math.max(0, progress))}%`;
}

function renderBadges(badges) {
    const section = document.getElementById('badge-section');
    const grid = document.getElementById('badge-grid');
    if (!grid || !section) return;

    if (!badges || badges.length === 0) {
        section.style.display = 'none';
        return;
    }

    section.style.display = 'block';
    grid.innerHTML = badges.map(b => `
        <div class="badge-item earned" title="${b.description || b.name}">
            <span class="badge-icon">${b.icon}</span>
            <span class="badge-name">${b.name}</span>
        </div>
    `).join('');
}

function showXPFloat(xp, bonus = false) {
    const el = document.createElement('div');
    el.className = `xp-float${bonus ? ' bonus' : ''}`;
    el.textContent = `+${xp} XP${bonus ? ' 보너스!' : ''}`;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 1600);
}

async function awardXP(action, wordId = null) {
    try {
        const body = { action };
        if (wordId) body.word_id = wordId;
        const result = await fetchAPI('/progress/xp', {
            method: 'POST',
            body: JSON.stringify(body)
        });

        showXPFloat(result.xp_gained, action === 'quiz_perfect');

        if (result.level_up) {
            showToast(`🎉 레벨 업! Lv.${result.level}`, 'success');
        }

        if (result.new_badges && result.new_badges.length > 0) {
            result.new_badges.forEach(badge => {
                showToast(`${badge.icon} 새 배지 획득: ${badge.name}!`, 'success');
            });
        }

        // Refresh gamification bar
        loadGamification();
        return result;
    } catch (e) {
        console.warn('XP award failed:', e);
    }
}

// ===================== Phase 3: Quiz Type Cards =====================

function initQuizTypeCards() {
    document.addEventListener('click', (e) => {
        const card = e.target.closest('.quiz-type-card');
        if (!card) return;

        const container = card.closest('.quiz-type-cards');
        if (!container) return;

        container.querySelectorAll('.quiz-type-card').forEach(c => c.classList.remove('selected'));
        card.classList.add('selected');

        const type = card.dataset.type;
        const select = document.getElementById('quiz-type-select');
        if (select) select.value = type;
    });
}

// ===================== Phase 3: Enhanced Batch Quiz =====================

// Extend batchQuizState for adaptive difficulty
let batchQuizConsecutiveCorrect = 0;
let batchQuizConsecutiveWrong = 0;
let batchQuizRetryQueue = [];

// Override startBatchQuiz to support new types
const _originalStartBatchQuiz = typeof startBatchQuiz === 'function' ? startBatchQuiz : null;

window.startBatchQuiz = async function() {
    const quizType = document.getElementById('quiz-type-select').value;
    const count = document.getElementById('quiz-count-select').value;

    batchQuizConsecutiveCorrect = 0;
    batchQuizConsecutiveWrong = 0;
    batchQuizRetryQueue = [];

    showLoading();
    try {
        const data = await fetchAPI(`/quiz/batch/generate?count=${count}&quiz_type=${quizType}`);
        batchQuizState = { questions: data.questions, current: 0, score: 0, answered: false };
        renderBatchQuestion();
    } catch (e) {
        showToast('퀴즈를 생성할 수 없습니다. 단어가 충분하지 않을 수 있습니다.', 'error');
    }
    hideLoading();
};

// Override renderBatchQuestion to support new types
window.renderBatchQuestion = function() {
    const { questions, current, score } = batchQuizState;
    const container = document.getElementById('quiz-container');

    if (current >= questions.length) {
        // Check retry queue
        if (batchQuizRetryQueue.length > 0) {
            batchQuizState.questions = batchQuizState.questions.concat(batchQuizRetryQueue);
            batchQuizRetryQueue = [];
            renderBatchQuestion();
            return;
        }

        const pct = Math.round((score / questions.length) * 100);
        let emoji = pct >= 80 ? '🎉' : pct >= 50 ? '👍' : '💪';

        // Award XP
        if (pct === 100 && questions.length >= 5) {
            awardXP('quiz_perfect');
        }

        container.innerHTML = `
            <div class="quiz-score">
                <div class="quiz-score-number">${emoji} ${pct}%</div>
                <div class="quiz-score-label">${questions.length}문제 중 ${score}개 정답</div>
                <button class="btn btn-primary btn-lg" style="margin-top:32px" onclick="startBatchQuiz()">다시 도전</button>
                <button class="btn btn-outline" style="margin-top:12px" onclick="showQuizStart()">퀴즈 설정으로</button>
            </div>
        `;
        return;
    }

    const q = questions[current];
    const progress = ((current) / questions.length) * 100;

    let consecutiveMsg = '';
    if (batchQuizConsecutiveCorrect >= 3) {
        consecutiveMsg = `<div class="quiz-consecutive-msg">🔥 연속 ${batchQuizConsecutiveCorrect}개 정답!</div>`;
    }
    if (batchQuizConsecutiveWrong >= 2) {
        consecutiveMsg = `<div class="quiz-consecutive-msg" style="color:#fbbf24">💡 힘내세요!</div>`;
    }

    let questionBody = '';

    if (q.type === 'listening' || q.type === 'dictation') {
        // Listening / Dictation: show speaker button
        const inputPart = q.type === 'dictation'
            ? `<div class="quiz-text-input-group">
                   <input type="text" class="quiz-text-input" id="quiz-spell-input" placeholder="들은 단어를 입력하세요..." autocomplete="off">
                   <button class="btn btn-primary" onclick="checkTextQuizAnswer()">제출</button>
               </div>`
            : `<div class="quiz-options">
                   ${q.options.map((opt, i) =>
                       `<div class="quiz-option" data-index="${i}" data-correct="${opt.correct}" onclick="checkBatchAnswer(this)">${opt.text}</div>`
                   ).join('')}
               </div>`;

        questionBody = `
            <div style="text-align:center;margin-bottom:20px">
                <button class="quiz-speaker-btn" onclick="playQuizAudio('${q.audio_text}', '${q.audio_lang}')" title="클릭하여 발음 듣기">🔊</button>
                <p style="margin-top:8px;color:var(--text-tertiary);font-size:0.85rem">클릭하여 발음을 들으세요</p>
            </div>
            <h3 style="margin-bottom:16px;text-align:center">${q.question}</h3>
            ${inputPart}
        `;
    } else if (q.type === 'spelling') {
        // Spelling: text input
        questionBody = `
            <h3 style="margin-bottom:16px;white-space:pre-line;text-align:center">${q.question}</h3>
            <div class="quiz-text-input-group">
                <input type="text" class="quiz-text-input" id="quiz-spell-input" placeholder="단어를 입력하세요..." autocomplete="off">
                <div style="display:flex;gap:8px">
                    <button class="quiz-hint-btn" onclick="showSpellingHint()">💡 힌트</button>
                    <button class="btn btn-primary" onclick="checkTextQuizAnswer()">제출</button>
                </div>
            </div>
        `;
    } else {
        // Multiple choice (original types)
        questionBody = `
            <h3 style="margin-bottom:24px;white-space:pre-line">${q.question}</h3>
            <div class="quiz-options">
                ${q.options.map((opt, i) =>
                    `<div class="quiz-option" data-index="${i}" data-correct="${opt.correct}" onclick="checkBatchAnswer(this)">${opt.text}</div>`
                ).join('')}
            </div>
        `;
    }

    // Adaptive hint
    let hintHtml = '';
    if (q.adaptive_hint) {
        hintHtml = `<div class="quiz-adaptive-hint">${q.adaptive_hint}</div>`;
    }

    container.innerHTML = `
        <div class="quiz-progress">
            ${current + 1} / ${questions.length} (정답: ${score})
            <div class="quiz-progress-bar"><div class="quiz-progress-fill" style="width:${progress}%"></div></div>
        </div>
        ${consecutiveMsg}
        <div class="quiz-question">
            ${questionBody}
            ${hintHtml}
        </div>
    `;
    batchQuizState.answered = false;

    // Focus text input if present
    const inp = document.getElementById('quiz-spell-input');
    if (inp) {
        inp.focus();
        inp.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') checkTextQuizAnswer();
        });
    }
};

// Audio playback for quiz
window.playQuizAudio = async function(text, lang) {
    try {
        const response = await fetchAPI('/tts/generate', {
            method: 'POST',
            body: JSON.stringify({ text: text, language: lang || 'en' })
        });
        if (response.audio_url) {
            const audio = new Audio(response.audio_url);
            audio.play();
        }
    } catch (e) {
        // Fallback to Web Speech API
        if (window.speechSynthesis) {
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.lang = lang === 'ja' ? 'ja-JP' : lang === 'zh' ? 'zh-CN' : 'en-US';
            window.speechSynthesis.speak(utterance);
        }
    }
};

// Spelling hint
let _spellingHintUsed = false;
window.showSpellingHint = function() {
    const q = batchQuizState.questions[batchQuizState.current];
    if (!q) return;
    const hint = q.hint || (q.answer ? q.answer[0] + '...' + q.answer[q.answer.length - 1] : '');
    showToast(`힌트: ${hint}`, 'info');
    _spellingHintUsed = true;
};

// Check text input answer (spelling / dictation)
window.checkTextQuizAnswer = function() {
    if (batchQuizState.answered) return;
    batchQuizState.answered = true;

    const q = batchQuizState.questions[batchQuizState.current];
    const input = document.getElementById('quiz-spell-input');
    if (!input || !q) return;

    const userAnswer = input.value.trim();
    const correctAnswer = q.answer;
    const isCorrect = userAnswer.toLowerCase() === correctAnswer.toLowerCase();

    if (isCorrect) {
        input.classList.add('correct');
        batchQuizState.score++;
        batchQuizConsecutiveCorrect++;
        batchQuizConsecutiveWrong = 0;
        awardXP('quiz_correct', q.word_id);
    } else {
        input.classList.add('wrong');
        batchQuizConsecutiveWrong++;
        batchQuizConsecutiveCorrect = 0;
        // Show correct answer
        const correctDiv = document.createElement('div');
        correctDiv.style.cssText = 'text-align:center;margin-top:12px;font-size:1.1rem;color:var(--accent-green)';
        correctDiv.innerHTML = `정답: <strong>${correctAnswer}</strong>`;
        input.parentElement.appendChild(correctDiv);
        // Add to retry queue
        batchQuizRetryQueue.push(q);
    }

    setTimeout(() => {
        batchQuizState.current++;
        renderBatchQuestion();
    }, isCorrect ? 800 : 1800);
};

// Override checkBatchAnswer for XP + adaptive
window.checkBatchAnswer = function(el) {
    if (batchQuizState.answered) return;
    batchQuizState.answered = true;
    const q = batchQuizState.questions[batchQuizState.current];
    const correct = el.dataset.correct === 'true';

    if (correct) {
        el.classList.add('correct');
        batchQuizState.score++;
        batchQuizConsecutiveCorrect++;
        batchQuizConsecutiveWrong = 0;
        awardXP('quiz_correct', q ? q.word_id : null);
    } else {
        el.classList.add('incorrect');
        document.querySelectorAll('.quiz-option').forEach(opt => {
            if (opt.dataset.correct === 'true') opt.classList.add('correct');
        });
        batchQuizConsecutiveWrong++;
        batchQuizConsecutiveCorrect = 0;
        // Add to retry queue
        if (q) batchQuizRetryQueue.push(q);
    }

    setTimeout(() => {
        batchQuizState.current++;
        renderBatchQuestion();
    }, 1200);
};

// Override showQuizStart to use new card UI
window.showQuizStart = function() {
    const container = document.getElementById('quiz-container');
    container.innerHTML = `
        <div class="quiz-start">
            <div class="quiz-icon">❓</div>
            <h2>단어 퀴즈</h2>
            <p>학습한 단어를 테스트해보세요.</p>

            <div class="quiz-type-cards" id="quiz-type-cards">
                <div class="quiz-type-card selected" data-type="mixed">
                    <span class="qtc-icon">📝</span>
                    <span class="qtc-name">종합</span>
                    <span class="qtc-desc">모든 유형 혼합</span>
                </div>
                <div class="quiz-type-card" data-type="meaning">
                    <span class="qtc-icon">🔤</span>
                    <span class="qtc-name">뜻→단어</span>
                    <span class="qtc-desc">뜻을 보고 단어 선택</span>
                </div>
                <div class="quiz-type-card" data-type="word">
                    <span class="qtc-icon">📖</span>
                    <span class="qtc-name">단어→뜻</span>
                    <span class="qtc-desc">단어를 보고 뜻 선택</span>
                </div>
                <div class="quiz-type-card" data-type="fill_blank">
                    <span class="qtc-icon">✏️</span>
                    <span class="qtc-name">빈칸채우기</span>
                    <span class="qtc-desc">문장 속 빈칸 완성</span>
                </div>
                <div class="quiz-type-card" data-type="listening">
                    <span class="qtc-icon">🎧</span>
                    <span class="qtc-name">리스닝</span>
                    <span class="qtc-desc">듣고 뜻 맞추기</span>
                </div>
                <div class="quiz-type-card" data-type="spelling">
                    <span class="qtc-icon">⌨️</span>
                    <span class="qtc-name">스펠링</span>
                    <span class="qtc-desc">뜻을 보고 직접 입력</span>
                </div>
                <div class="quiz-type-card" data-type="dictation">
                    <span class="qtc-icon">🎤</span>
                    <span class="qtc-name">딕테이션</span>
                    <span class="qtc-desc">듣고 직접 입력</span>
                </div>
            </div>

            <select id="quiz-type-select" style="display:none">
                <option value="mixed">혼합</option>
                <option value="word">단어→뜻</option>
                <option value="meaning">뜻→단어</option>
                <option value="fill_blank">빈칸 채우기</option>
                <option value="listening">리스닝</option>
                <option value="spelling">스펠링</option>
                <option value="dictation">딕테이션</option>
            </select>

            <div class="quiz-setup">
                <div class="option-group">
                    <label>문제 수</label>
                    <select id="quiz-count-select">
                        <option value="5">5문제</option>
                        <option value="10" selected>10문제</option>
                        <option value="20">20문제</option>
                    </select>
                </div>
            </div>
            <button class="btn btn-primary btn-lg" onclick="startBatchQuiz()">퀴즈 시작</button>
            <p style="margin-top:12px;color:var(--text-tertiary);font-size:0.85rem">또는</p>
            <button class="btn btn-outline" onclick="startQuiz()">AI 퀴즈 (1문제씩)</button>
        </div>
    `;
};

// ===================== Phase 3: Pronunciation Comparison =====================

window.startPronunciation = function(targetWord, btnElement) {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        showToast('이 브라우저는 음성 인식을 지원하지 않습니다.', 'error');
        return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = 'en-US';
    recognition.interimResults = false;
    recognition.maxAlternatives = 3;

    btnElement.classList.add('recording');
    btnElement.textContent = '🎤 녹음 중...';

    recognition.start();

    recognition.onresult = (event) => {
        btnElement.classList.remove('recording');
        btnElement.textContent = '🎤 내 발음 녹음';

        const results = Array.from(event.results[0]);
        const transcripts = results.map(r => r.transcript.toLowerCase().trim());
        const target = targetWord.toLowerCase().trim();
        const match = transcripts.some(t => t === target || t.includes(target));

        const resultEl = btnElement.parentElement.querySelector('.pronunciation-result');
        if (resultEl) {
            if (match) {
                resultEl.textContent = '✅ 일치!';
                resultEl.className = 'pronunciation-result match';
            } else {
                resultEl.textContent = `❌ "${transcripts[0]}" → 다시 시도`;
                resultEl.className = 'pronunciation-result mismatch';
            }
        }
    };

    recognition.onerror = (event) => {
        btnElement.classList.remove('recording');
        btnElement.textContent = '🎤 내 발음 녹음';
        showToast('음성 인식 오류: ' + event.error, 'error');
    };

    recognition.onend = () => {
        btnElement.classList.remove('recording');
        btnElement.textContent = '🎤 내 발음 녹음';
    };
};

// ===================== Phase 3: Related Words in Word Detail =====================

const _originalShowWordDetail = showWordDetail;
window.showWordDetail = async function(wordId) {
    showLoading();
    try {
        const word = await fetchAPI(`/words/${wordId}`);
        let synonymsHtml = '';
        if (word.synonyms_list && word.synonyms_list.length > 0) {
            synonymsHtml = `
                <div style="margin-top:12px">
                    <strong>유의어:</strong>
                    <ul style="margin:4px 0 0 20px;color:var(--text-secondary)">
                        ${word.synonyms_list.map(s => `<li><b>${s.word}</b>: ${s.nuance}</li>`).join('')}
                    </ul>
                </div>
            `;
        }

        let examplesHtml = '';
        if (word.example_sentences && word.example_sentences.length > 0) {
            examplesHtml = `
                <div style="margin-top:12px">
                    <strong>예문:</strong>
                    <ul style="margin:4px 0 0 20px;color:var(--text-secondary);font-style:italic">
                        ${word.example_sentences.map(e => `<li>"${e}"</li>`).join('')}
                    </ul>
                </div>
            `;
        }

        // Pronunciation section
        const pronunciationSection = `
            <div class="pronunciation-section">
                <button class="btn-icon btn-icon-lg" onclick="speak('${word.word}')" title="발음 듣기">🔊</button>
                <button class="btn-record" onclick="startPronunciation('${word.word}', this)">🎤 내 발음 녹음</button>
                <span class="pronunciation-result"></span>
            </div>
        `;

        document.getElementById('word-detail').innerHTML = `
            <h2 style="color:var(--accent-purple-light);margin-bottom:8px">${word.word}</h2>
            <div style="color:var(--text-secondary);margin-bottom:16px;font-family:serif;font-size:1.1em">${word.pronunciation || ''}</div>
            ${pronunciationSection}
            <p><strong>품사:</strong> ${word.pos || '-'}</p>
            <p><strong>레벨:</strong> ${word.cefr_level || '-'}</p>
            <p><strong>한국어 뜻:</strong> ${word.korean_meaning || '-'}</p>
            <p><strong>어원:</strong> ${word.etymology || '-'}</p>
            <p><strong>출처:</strong> ${word.source_document || '-'}</p>
            ${synonymsHtml}
            ${examplesHtml}
            <div style="margin-top:16px;padding:16px;background:var(--glass-bg);border-radius:8px">
                <strong>원문:</strong><br>
                <em>"${word.original_sentence || 'N/A'}"</em>
            </div>
            <div class="related-words-section" id="related-words-${wordId}">
                <h4>연관 단어</h4>
                <div class="related-words-loading" style="color:var(--text-tertiary);font-size:0.85rem">로딩 중...</div>
            </div>
        `;
        openModal('word-modal');

        // Load related words async
        loadRelatedWords(wordId);
    } catch (error) {
        showToast(`단어 정보 로드 실패: ${error.message}`, 'error');
    }
    hideLoading();
};

async function loadRelatedWords(wordId) {
    try {
        const data = await fetchAPI(`/words/${wordId}/related`);
        const container = document.getElementById(`related-words-${wordId}`);
        if (!container) return;

        let tagsHtml = '';

        if (data.synonyms && data.synonyms.length > 0) {
            tagsHtml += data.synonyms.map(s =>
                `<span class="related-tag synonym" ${s.word_id ? `onclick="showWordDetail(${s.word_id})"` : ''} title="${s.nuance || '유의어'}">${s.word}</span>`
            ).join('');
        }

        if (data.same_level && data.same_level.length > 0) {
            tagsHtml += data.same_level.map(w =>
                `<span class="related-tag same-level" onclick="showWordDetail(${w.word_id})" title="${w.korean_meaning || ''}">${w.word}</span>`
            ).join('');
        }

        if (tagsHtml) {
            container.innerHTML = `<h4>연관 단어</h4>${tagsHtml}`;
        } else {
            container.innerHTML = '<h4>연관 단어</h4><span style="color:var(--text-tertiary);font-size:0.85rem">연관 단어가 없습니다.</span>';
        }
    } catch (e) {
        console.warn('Related words load failed:', e);
    }
}

// ===================== Phase 3: SRS Settings =====================

// Extend saveSettings to include SRS algorithm
const _originalSaveSettings = window.saveSettings;
window.saveSettings = async function() {
    const vocabPath = document.getElementById('obsidian-vocab-path').value;
    const dailyPath = document.getElementById('obsidian-daily-path').value;
    const srsAlgorithm = document.getElementById('srs-algorithm-select');

    try {
        await fetchAPI('/settings/obsidian', {
            method: 'POST',
            body: JSON.stringify({ vocab_path: vocabPath, daily_path: dailyPath })
        });

        if (srsAlgorithm) {
            await fetchAPI('/settings/srs', {
                method: 'POST',
                body: JSON.stringify({ algorithm: srsAlgorithm.value })
            });
        }

        showToast('설정이 저장되었습니다.', 'success');
        document.getElementById('settings-modal').classList.remove('active');
    } catch (error) {
        showToast('설정 저장 실패', 'error');
    }
};

// Load SRS setting on settings open
const _originalShowSettingsModal = showSettingsModal;
window.showSettingsModal = function() {
    openModal('settings-modal');
    loadObsidianSettings();
    // Load SRS algorithm
    fetchAPI('/settings/srs').then(data => {
        const select = document.getElementById('srs-algorithm-select');
        if (select && data.algorithm) {
            select.value = data.algorithm;
        }
    }).catch(() => {});
};

// ===================== Phase 3: Enhanced submitReview with XP =====================

const _originalSubmitReview = submitReview;
window.submitReview = async function(wordId, quality) {
    try {
        const result = await fetchAPI('/reviews', {
            method: 'POST',
            body: JSON.stringify({ word_id: wordId, quality: quality })
        });
        showToast(`다음 복습: ${result.next_review}`, 'info');

        // XP float for review
        if (result.xp_gained) {
            showXPFloat(result.xp_gained);
        }

        // Move to next word
        const card = document.querySelector(`[data-word-id="${wordId}"]`);
        if (card) card.style.opacity = '0.5';

        // Refresh gamification bar
        loadGamification();
    } catch (error) {
        showToast(`복습 기록 실패: ${error.message}`, 'error');
    }
};
