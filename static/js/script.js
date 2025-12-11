document.addEventListener('DOMContentLoaded', () => {
    // Fetch Filters
    fetch('/api/filters')
        .then(response => response.json())
        .then(data => {
            const categorySelect = document.getElementById('category');
            const collegeSelect = document.getElementById('college');
            const departmentSelect = document.getElementById('department');
            const yearSelect = document.getElementById('year');

            data.categories.forEach(cat => {
                const option = document.createElement('option');
                option.value = cat;
                option.textContent = cat;
                categorySelect.appendChild(option);
            });

            data.colleges.forEach(col => {
                const option = document.createElement('option');
                option.value = col.code;
                option.textContent = col.name;
                collegeSelect.appendChild(option);
            });

            data.departments.forEach(dept => {
                const option = document.createElement('option');
                option.value = dept.code;
                option.textContent = dept.name;
                departmentSelect.appendChild(option);
            });

            data.years.forEach(year => {
                const option = document.createElement('option');
                option.value = year;
                option.textContent = year;
                yearSelect.appendChild(option);
            });
        });

    // Handle Search
    document.getElementById('searchForm').addEventListener('submit', (e) => {
        e.preventDefault();

        const payload = {
            cutoff: document.getElementById('cutoff').value,
            category: document.getElementById('category').value,
            college_code: document.getElementById('college').value,
            branch_code: document.getElementById('department').value,
            year: document.getElementById('year').value
        };

        const btn = e.target.querySelector('button');
        const originalText = btn.textContent;
        btn.textContent = 'Searching...';
        btn.disabled = true;

        fetch('/api/search', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
            .then(response => response.json())
            .then(data => {
                const easyList = document.getElementById('easyList');
                const maybeList = document.getElementById('maybeList');
                const rareList = document.getElementById('rareList');

                easyList.innerHTML = '';
                maybeList.innerHTML = '';
                rareList.innerHTML = '';

                const renderItem = (item) => {
                    const yearLabel = item.is_prediction ? 'Predicted based on 3-year avg' : `Year: ${item.year}`;
                    return `
                        <div class="result-card">
                            <div class="result-header">
                                <h4>${item.college_name}</h4>
                                <span class="cutoff-badge" title="Predicted Cutoff">${item.cutoff}</span>
                            </div>
                            <p class="result-qs">${item.department}</p>
                            <p class="result-meta">${yearLabel}</p>
                        </div>
                    `;
                };

                const renderColumn = (container, items, emptyMsg) => {
                    if (items.length === 0) {
                        container.innerHTML = `<div class="empty-msg">${emptyMsg}</div>`;
                    } else {
                        items.forEach(item => {
                            container.innerHTML += renderItem(item);
                        });
                    }
                };

                renderColumn(easyList, data.easy, 'No safe options found.');
                renderColumn(maybeList, data.maybe, 'No borderline options found.');
                renderColumn(rareList, data.rare, 'No ambitious options found.');

                document.getElementById('resultsContainer').classList.remove('hidden');
            })
            .catch(err => {
                console.error('Search failed:', err);
                alert('An error occurred while searching. Please try again.');
            })
            .finally(() => {
                btn.textContent = originalText;
                btn.disabled = false;
            });
    });

    // Chat Widget Logic
    // Chat Widget Logic
    const chatToggle = document.getElementById('chatToggle');
    const chatClose = document.getElementById('chatClose');
    const sendBtn = document.getElementById('sendMessage');
    const userInput = document.getElementById('userMessage');
    const messagesContainer = document.getElementById('chatMessages');

    function toggleChat() {
        document.body.classList.toggle('chat-active');
        if (document.body.classList.contains('chat-active')) {
            setTimeout(() => userInput.focus(), 100); // Focus after transition starts
        }
    }

    chatToggle.addEventListener('click', toggleChat);
    chatClose.addEventListener('click', () => document.body.classList.remove('chat-active'));

    function formatMessage(text) {
        // 1. Escape HTML (basic)
        let html = text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");

        // 2. Bold: **text** -> <strong>text</strong>
        html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');

        // 3. Italic: *text* -> <em>text</em> (Careful not to match list items)
        html = html.replace(/([^*]|^)\*(?!\s)(.*?)\*/g, '$1<em>$2</em>');

        // 4. List Items: "* item" or "- item" at start of line -> "• item"
        // We look for * followed by space
        html = html.replace(/(^|\n)\*\s/g, '$1• ');
        html = html.replace(/(^|\n)-\s/g, '$1• ');

        return html;
    }

    function addMessage(text, sender) {
        const div = document.createElement('div');
        div.classList.add('message', sender);
        div.innerHTML = formatMessage(text);
        messagesContainer.appendChild(div);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    function sendMessage() {
        const text = userInput.value.trim();
        if (!text) return;

        addMessage(text, 'user');
        userInput.value = '';

        fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text })
        })
            .then(response => response.json())
            .then(data => {
                addMessage(data.response, 'bot');
            })
            .catch(() => {
                addMessage("Sorry, I'm having trouble connecting to the AI right now.", 'bot');
            });
    }

    sendBtn.addEventListener('click', sendMessage);
    userInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') sendMessage();
    });
});
