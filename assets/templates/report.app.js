(function initTheme() {
            var saved = localStorage.getItem('openspec-theme');
            if (!saved) saved = window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', saved);
        })();
        function toggleTheme() {
            var current = document.documentElement.getAttribute('data-theme') || 'dark';
            var next = current === 'dark' ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', next);
            localStorage.setItem('openspec-theme', next);
            var icon = document.getElementById('themeIcon');
            if (icon) icon.textContent = next === 'dark' ? '🌙' : '☀️';
        }
        function syncThemeIcon() {
            var theme = document.documentElement.getAttribute('data-theme') || 'dark';
            var icon = document.getElementById('themeIcon');
            if (icon) icon.textContent = theme === 'dark' ? '🌙' : '☀️';
        }

const boot = window.reportBoot || {};
window.i18nData = boot.i18nData || {};
window.currentLang = boot.currentLang || 'en';
window.reportBuildId = boot.reportBuildId || '';
window.reportManifest = boot.reportManifest || {};
window.embeddedSummaryData = boot.embeddedSummaryData || {};
window.reportState = {
            tab: 'all',
            specFilter: 'all',
            focusChangeKey: '',
            focusSpecId: '',
            selectedChangeKey: '',
            selectedSpecId: '',
            copiedSpecId: '',
            specUiState: {
                cards: {},
                sections: {},
            },
            summaryLoaded: true,
            loadingParts: {},
            bundleData: null,
            data: {
                project_name: window.embeddedSummaryData.project_name,
                project_path: window.embeddedSummaryData.project_path,
                generated_at: window.embeddedSummaryData.generated_at,
                summary: window.embeddedSummaryData.summary || {},
                spec_summary: window.embeddedSummaryData.spec_summary || {},
                config: window.embeddedSummaryData.config || {},
                active_changes: null,
                archived_changes: null,
                specs: null,
            },
        };

        function applyTranslations(lang) {
            const translations = window.i18nData[lang] || {};
            document.querySelectorAll('[data-i18n]').forEach(el => {
                const key = el.getAttribute('data-i18n');
                if (translations[key]) {
                    el.textContent = translations[key];
                }
            });
        }

        function translate(key, fallback) {
            const translations = window.i18nData[window.currentLang] || {};
            return translations[key] || fallback;
        }

        function escapeHtml(value) {
            return String(value == null ? '' : value)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');
        }

        function getStatusIcon(status) {
            return {
                completed: '✓',
                in_progress: '◐',
                not_started: '○',
            }[status] || '?';
        }

        function getStatusText(status) {
            return translate(status, status);
        }

        function setText(id, value) {
            const el = document.getElementById(id);
            if (el) {
                el.textContent = value;
            }
        }

        function highlightElement(el) {
            if (!el) {
                return;
            }
            el.classList.add('focused');
            el.scrollIntoView({ behavior: 'smooth', block: 'center' });
            window.setTimeout(function() {
                el.classList.remove('focused');
            }, 2200);
        }

        function updateHashFromState() {
            const params = new URLSearchParams();
            if (window.reportState.tab && window.reportState.tab !== 'all') {
                params.set('tab', window.reportState.tab);
            }
            if (window.reportState.tab === 'specs' && window.reportState.specFilter && window.reportState.specFilter !== 'all') {
                params.set('filter', window.reportState.specFilter);
            }
            if (window.reportState.selectedChangeKey) {
                params.set('change', window.reportState.selectedChangeKey);
            }
            if (window.reportState.selectedSpecId) {
                params.set('spec', window.reportState.selectedSpecId);
            }
            const hash = params.toString();
            const newUrl = hash
                ? window.location.pathname + window.location.search + '#' + hash
                : window.location.pathname + window.location.search;
            window.history.replaceState(null, '', newUrl);
        }

        function getSpecStateStorageKey() {
            const buildId = window.reportBuildId || 'dev';
            return 'openspec-tracker:spec-ui:' + buildId;
        }

        function loadSpecUiState() {
            try {
                const raw = window.localStorage.getItem(getSpecStateStorageKey());
                if (!raw) {
                    return;
                }
                const parsed = JSON.parse(raw);
                window.reportState.specUiState.cards = parsed.cards || {};
                window.reportState.specUiState.sections = parsed.sections || {};
            } catch (error) {
                console.warn('Failed to load spec UI state.', error);
            }
        }

        function saveSpecUiState() {
            try {
                window.localStorage.setItem(getSpecStateStorageKey(), JSON.stringify(window.reportState.specUiState));
            } catch (error) {
                console.warn('Failed to save spec UI state.', error);
            }
        }

        function isSpecCardOpen(specId) {
            return !!window.reportState.specUiState.cards[specId];
        }

        function isSpecSectionOpen(sectionKey) {
            return !!window.reportState.specUiState.sections[sectionKey];
        }

        function buildSpecLink(specId) {
            const params = new URLSearchParams();
            params.set('tab', 'specs');
            params.set('spec', specId);
            if (window.reportState.specFilter && window.reportState.specFilter !== 'all') {
                params.set('filter', window.reportState.specFilter);
            }
            return window.location.href.split('#')[0] + '#' + params.toString();
        }

        async function copyText(text) {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(text);
                return;
            }
            const textarea = document.createElement('textarea');
            textarea.value = text;
            textarea.setAttribute('readonly', '');
            textarea.style.position = 'absolute';
            textarea.style.left = '-9999px';
            document.body.appendChild(textarea);
            textarea.select();
            document.execCommand('copy');
            textarea.remove();
        }

        async function copySpecLink(specId) {
            const url = buildSpecLink(specId);
            await copyText(url);
            window.reportState.copiedSpecId = specId;
            renderSpecsView();
            window.setTimeout(function() {
                if (window.reportState.copiedSpecId === specId) {
                    window.reportState.copiedSpecId = '';
                    renderSpecsView();
                }
            }, 1800);
        }

        function findSpecById(specId) {
            const data = window.reportState.data;
            if (!data || !specId) {
                return null;
            }
            const bundleSpecs = window.reportState.bundleData && Array.isArray(window.reportState.bundleData.specs)
                ? window.reportState.bundleData.specs
                : [];
            const specs = Array.isArray(data.specs) ? data.specs : bundleSpecs;
            return specs.find(function(spec) {
                return spec.id === specId;
            }) || null;
        }

        function resolveArtifactUrl(part) {
            if (!window.reportManifest || !window.reportManifest[part]) {
                return '';
            }
            const buildId = window.reportBuildId || '';
            return buildId ? window.reportManifest[part] + '?v=' + encodeURIComponent(buildId) : window.reportManifest[part];
        }

        async function fetchJson(url) {
            const response = await fetch(url, { cache: 'no-store' });
            if (!response.ok) {
                throw new Error('HTTP ' + response.status);
            }
            return await response.json();
        }

        function getBundleFallbackPart(part) {
            const bundle = window.reportState.bundleData || window.reportBundleData || {};
            if (part === 'summary') {
                return {
                    project_name: bundle.project_name,
                    project_path: bundle.project_path,
                    generated_at: bundle.generated_at,
                    summary: bundle.summary || {},
                    spec_summary: bundle.spec_summary || {},
                    config: bundle.config || {},
                    manifest: window.reportManifest || {},
                };
            }
            if (part === 'active_changes') {
                return {
                    project_name: bundle.project_name,
                    project_path: bundle.project_path,
                    generated_at: bundle.generated_at,
                    changes: bundle.active_changes || [],
                };
            }
            if (part === 'archived_changes') {
                return {
                    project_name: bundle.project_name,
                    project_path: bundle.project_path,
                    generated_at: bundle.generated_at,
                    changes: bundle.archived_changes || [],
                };
            }
            if (part === 'specs') {
                return {
                    project_name: bundle.project_name,
                    project_path: bundle.project_path,
                    generated_at: bundle.generated_at,
                    spec_summary: bundle.spec_summary || {},
                    specs: bundle.specs || [],
                };
            }
            return null;
        }

        function applyLoadedPart(part, payload) {
            if (!payload) {
                return;
            }
            if (part === 'summary') {
                window.reportState.data.project_name = payload.project_name || window.reportState.data.project_name;
                window.reportState.data.project_path = payload.project_path || window.reportState.data.project_path;
                window.reportState.data.generated_at = payload.generated_at || window.reportState.data.generated_at;
                window.reportState.data.summary = payload.summary || window.reportState.data.summary;
                window.reportState.data.spec_summary = payload.spec_summary || window.reportState.data.spec_summary;
                window.reportState.data.config = payload.config || window.reportState.data.config;
                window.reportState.summaryLoaded = true;
                return;
            }
            if (part === 'active_changes' || part === 'archived_changes') {
                window.reportState.data[part] = payload.changes || [];
                return;
            }
            if (part === 'specs') {
                window.reportState.data.specs = payload.specs || [];
                window.reportState.data.spec_summary = payload.spec_summary || window.reportState.data.spec_summary;
            }
        }

        async function loadBundleData() {
            if (window.reportBundleData) {
                window.reportState.bundleData = window.reportBundleData;
                return window.reportState.bundleData;
            }
            if (window.reportState.bundleData) {
                return window.reportState.bundleData;
            }
            if (window.reportManifest && window.reportManifest.bundle_script) {
                await new Promise(function(resolve) {
                    if (window.reportBundleData) {
                        resolve();
                        return;
                    }
                    const script = document.createElement('script');
                    script.src = resolveArtifactUrl('bundle_script');
                    script.async = true;
                    script.onload = function() { resolve(); };
                    script.onerror = function() { resolve(); };
                    document.head.appendChild(script);
                });
                if (window.reportBundleData) {
                    window.reportState.bundleData = window.reportBundleData;
                }
            }
            if (!window.reportState.bundleData) {
                window.reportState.bundleData = {};
            }
            return window.reportState.bundleData;
        }

        async function loadDataPart(part) {
            if (part === 'summary' && window.reportState.summaryLoaded) {
                return window.reportState.data;
            }
            if ((part === 'active_changes' || part === 'archived_changes' || part === 'specs') && window.reportState.data[part] !== null) {
                return window.reportState.data[part];
            }
            if (window.reportState.loadingParts[part]) {
                return await window.reportState.loadingParts[part];
            }
            const promise = (async function() {
                let payload = null;
                try {
                    if (window.reportManifest && window.reportManifest[part]) {
                        payload = await fetchJson(resolveArtifactUrl(part));
                    }
                } catch (error) {
                    console.warn('Failed to load report part ' + part + ', trying bundle fallback.', error);
                }
                if (!payload) {
                    await loadBundleData();
                    payload = getBundleFallbackPart(part);
                }
                applyLoadedPart(part, payload);
                if (part === 'summary') {
                    return window.reportState.data;
                }
                return payload;
            })();
            window.reportState.loadingParts[part] = promise;
            try {
                return await promise;
            } finally {
                delete window.reportState.loadingParts[part];
            }
        }

        async function ensureDataParts(parts) {
            await Promise.all(parts.map(function(part) {
                return loadDataPart(part);
            }));
        }

        function focusRenderedChange() {
            const key = window.reportState.focusChangeKey;
            if (!key) {
                return;
            }
            const target = Array.from(document.querySelectorAll('.change-item[data-change-key]')).find(function(el) {
                return el.getAttribute('data-change-key') === key;
            });
            if (!target) {
                return;
            }
            const details = target.querySelector('.task-details');
            if (details) {
                details.classList.add('show');
            }
            highlightElement(target);
            window.reportState.focusChangeKey = '';
        }

        function focusRenderedSpec() {
            const specId = window.reportState.focusSpecId;
            if (!specId) {
                return;
            }
            const target = Array.from(document.querySelectorAll('.spec-card[data-spec-id]')).find(function(el) {
                return el.getAttribute('data-spec-id') === specId;
            });
            if (!target) {
                return;
            }
            target.open = true;
            highlightElement(target);
            window.reportState.focusSpecId = '';
        }

        function findChangeByKey(changeKey) {
            const data = window.reportState.data;
            if (!data || !changeKey) {
                return null;
            }
            const activeChanges = Array.isArray(data.active_changes) ? data.active_changes : ((window.reportState.bundleData && window.reportState.bundleData.active_changes) || []);
            const archivedChanges = Array.isArray(data.archived_changes) ? data.archived_changes : ((window.reportState.bundleData && window.reportState.bundleData.archived_changes) || []);
            return activeChanges.concat(archivedChanges).find(function(change) {
                return change.change_key === changeKey;
            }) || null;
        }

        async function jumpToChange(changeKey, options) {
            const config = options || {};
            const change = findChangeByKey(changeKey);
            if (!change) {
                return;
            }
            window.reportState.selectedChangeKey = changeKey;
            window.reportState.selectedSpecId = '';
            window.reportState.focusChangeKey = changeKey;
            await showTab(change.kind === 'archived' ? 'archived' : 'active', null, {
                preserveSelection: true,
                syncHash: config.syncHash !== false,
            });
            focusRenderedChange();
        }

        async function jumpToSpec(specId, options) {
            const config = options || {};
            const spec = findSpecById(specId);
            if (!spec) {
                return;
            }
            window.reportState.selectedSpecId = specId;
            window.reportState.selectedChangeKey = '';
            window.reportState.focusSpecId = specId;
            setSpecFilter(config.filter || 'all', null, {
                preserveSelection: true,
                syncHash: false,
            });
            await showTab('specs', null, {
                preserveSelection: true,
                syncHash: config.syncHash !== false,
            });
            focusRenderedSpec();
        }

        async function restoreStateFromHash() {
            const rawHash = window.location.hash.replace(/^#/, '');
            const params = new URLSearchParams(rawHash);
            const changeKey = params.get('change') || '';
            const specId = params.get('spec') || '';
            const tab = params.get('tab') || 'all';
            const filter = params.get('filter') || 'all';

            if (changeKey) {
                const change = findChangeByKey(changeKey);
                if (change) {
                    window.reportState.specFilter = 'all';
                    await jumpToChange(changeKey, { syncHash: false });
                    return;
                }
            }

            if (specId) {
                const spec = findSpecById(specId);
                if (spec) {
                    await jumpToSpec(specId, {
                        filter: filter || 'all',
                        syncHash: false,
                    });
                    return;
                }
            }

            window.reportState.selectedChangeKey = '';
            window.reportState.selectedSpecId = '';
            if (tab === 'specs') {
                setSpecFilter(filter || 'all', null, {
                    preserveSelection: false,
                    syncHash: false,
                });
            }
            await showTab(tab, null, {
                preserveSelection: false,
                syncHash: false,
            });
        }

        function formatTimestamp(value) {
            if (!value) {
                return '';
            }
            const date = new Date(value);
            if (Number.isNaN(date.getTime())) {
                return value;
            }
            return date.toLocaleString(window.currentLang === 'zh_CN' ? 'zh-CN' : 'en-US', {
                hour12: false,
            });
        }

        function renderSummary() {
            const data = window.reportState.data;
            if (!data) {
                return;
            }
            const summary = data.summary || {};
            setText('generatedAtValue', formatTimestamp(data.generated_at));
            setText('projectPathValue', data.project_path || '');
            setText('totalChangesValue', summary.total_changes || 0);
            setText('completedChangesValue', summary.completed_changes || 0);
            setText('inProgressChangesValue', summary.in_progress_changes || 0);
            setText('totalTasksValue', summary.total_tasks || 0);
            setText('completedTasksValue', summary.completed_tasks || 0);
            setText('specCountValue', summary.spec_count || 0);
            setText('rulesCountValue', summary.rules_count || 0);
            setText('overallPercentageValue', (summary.overall_percentage || 0) + '%');
            setText('completedChangesDetailValue', summary.completed_changes || 0);
            setText('completedTasksDetailValue', summary.completed_tasks || 0);
            setText('allCountValue', summary.total_changes || 0);
            setText('activeCountValue', summary.active_count || 0);
            setText('archivedCountValue', summary.archived_count || 0);
            setText('specCountTabValue', summary.spec_count || 0);
            const circle = document.getElementById('overallProgressCircle');
            if (circle) {
                const percentage = summary.overall_percentage || 0;
                circle.style.strokeDashoffset = percentage > 0 ? String(327 * (1 - percentage / 100)) : '327';
            }
        }

        function renderTaskList(tasks) {
            if (!tasks || !tasks.length) {
                return '<div class="task-item"><span class="task-desc" style="color: #6c7086;">' + escapeHtml(translate('no_tasks', 'No tasks')) + '</span></div>';
            }
            return tasks.map(function(task) {
                const completed = task.status === 'completed';
                const taskClass = completed ? 'completed' : 'pending';
                const taskIcon = completed ? '✓' : '';
                const taskNumber = task.number ? '<strong>' + escapeHtml(task.number) + '</strong> ' : '';
                return '<div class="task-item"><div class="task-checkbox ' + taskClass + '">' + taskIcon + '</div><span class="task-desc">' + taskNumber + escapeHtml(task.description) + '</span></div>';
            }).join('');
        }

        function renderChangeItem(change, type, index) {
            const statusClass = change.status || 'not_started';
            const statusIcon = getStatusIcon(statusClass);
            const statusText = getStatusText(statusClass);
            const detailsId = type + '-' + index;
            const linkedSpecs = (change.linked_specs || []).length
                ? '<div class="spec-chip-row">' + (change.linked_specs || []).map(function(spec) {
                    return '<button type="button" class="spec-chip link-chip jump-to-spec" data-spec-id="' + escapeHtml(spec.id) + '">' + escapeHtml(spec.title) + '</button>';
                }).join('') + '</div>'
                : '';
            return '<div class="change-item" data-change-key="' + escapeHtml(change.change_key || '') + '">' +
                '<div class="change-row" data-type="' + type + '" data-row="' + detailsId + '">' +
                '<div class="status-indicator ' + statusClass + '">' + statusIcon + '</div>' +
                '<div><div class="change-name">' + escapeHtml(change.name) + '</div><div class="change-meta">' + escapeHtml(statusText) + '</div></div>' +
                '<div>' + (change.completed_task_count || 0) + '/' + (change.task_count || 0) + '</div>' +
                '<div class="row-progress"><div class="row-progress-bar"><div class="row-progress-fill ' + statusClass + '" style="width: ' + (change.completion_percentage || 0) + '%"></div></div><span>' + (change.completion_percentage || 0) + '%</span></div>' +
                '<div><button class="action-btn" onclick="toggleDetails(\'' + detailsId + '\')">' + escapeHtml(translate('details', 'Details')) + '</button></div>' +
                '</div>' +
                '<div class="task-details" id="details-' + detailsId + '"><div class="task-list">' + renderTaskList(change.tasks) + '</div>' + linkedSpecs + '</div>' +
                '</div>';
        }

        function renderChanges() {
            const data = window.reportState.data;
            const container = document.getElementById('changes-list-container');
            if (!container || !data) {
                return;
            }
            const activeLoaded = Array.isArray(data.active_changes);
            const archivedLoaded = Array.isArray(data.archived_changes);
            if (
                (window.reportState.tab === 'active' && !activeLoaded)
                || (window.reportState.tab === 'archived' && !archivedLoaded)
                || ((window.reportState.tab === 'all' || window.reportState.tab === 'tree' || window.reportState.tab === 'timeline') && (!activeLoaded || !archivedLoaded))
            ) {
                container.innerHTML = '<div class="change-item"><div class="change-row" data-empty="true"><div class="empty-state" style="grid-column: 1/-1;">Loading report data...</div></div></div>';
                return;
            }
            let changes = [];
            if (window.reportState.tab === 'active') {
                changes = (data.active_changes || []).map(function(change, index) {
                    return renderChangeItem(change, 'active', index);
                });
            } else if (window.reportState.tab === 'archived') {
                changes = (data.archived_changes || []).map(function(change, index) {
                    return renderChangeItem(change, 'archived', index);
                });
            } else {
                changes = (data.active_changes || []).map(function(change, index) {
                    return renderChangeItem(change, 'active', index);
                }).concat((data.archived_changes || []).map(function(change, index) {
                    return renderChangeItem(change, 'archived', index);
                }));
            }
            if (!changes.length) {
                const emptyText = window.reportState.tab === 'archived'
                    ? translate('no_archived_changes', 'No archived changes')
                    : translate('no_active_changes', 'No active changes');
                container.innerHTML = '<div class="change-item"><div class="change-row" data-empty="true"><div class="empty-state" style="grid-column: 1/-1;">' + escapeHtml(emptyText) + '</div></div></div>';
                return;
            }
            container.innerHTML = changes.join('');
            focusRenderedChange();
        }

        function renderConfig() {
            const data = window.reportState.data;
            if (!data) {
                return;
            }
            setText('configSchemaValue', (data.config && data.config.schema) || 'spec-driven');
            setText('configPathValue', (data.config && data.config.path) || '');
        }

        function getSpecImplementationBucketLabel(bucket) {
            return {
                active: translate('spec_filter_active', 'Active'),
                archived: translate('spec_filter_archived', 'Archived'),
                completed: translate('spec_filter_completed', 'Completed'),
                unlinked: translate('spec_filter_unlinked', 'Not Started'),
            }[bucket] || bucket;
        }

        function getSpecImplementationSubtitle(spec) {
            const implementation = spec.implementation || {};
            if (implementation.bucket === 'unlinked') {
                return implementation.label || translate('spec_filter_unlinked', 'Not Started');
            }
            return implementation.label || getSpecImplementationBucketLabel(implementation.bucket || '');
        }

        function getSpecImplementationPercent(spec) {
            const implementation = spec.implementation || {};
            if (implementation.completion_percentage == null) {
                return '';
            }
            return implementation.completion_percentage + '%';
        }

        function getSpecCardOpen(specId) {
            if (window.reportState.selectedSpecId === specId || window.reportState.focusSpecId === specId) {
                return true;
            }
            return isSpecCardOpen(specId);
        }

        function renderSpecListWithToggle(items, emptyText, itemLabelKey, sectionKey) {
            if (!items.length) {
                return '<p>' + escapeHtml(emptyText) + '</p>';
            }
            const previewCount = 4;
            const previewItems = items.slice(0, previewCount);
            const remainingItems = items.slice(previewCount);
            const previewList = '<ul>' + previewItems.map(function(item) {
                return '<li>' + escapeHtml(item) + '</li>';
            }).join('') + '</ul>';
            if (!remainingItems.length) {
                return previewList;
            }
            const moreLabel = remainingItems.length + ' ' + translate(itemLabelKey, itemLabelKey);
            const fullList = '<ul class="spec-list-full">' + remainingItems.map(function(item) {
                return '<li>' + escapeHtml(item) + '</li>';
            }).join('') + '</ul>';
            const open = isSpecSectionOpen(sectionKey) ? ' open' : '';
            return previewList +
                '<details class="spec-inline-details" data-inline-key="' + escapeHtml(sectionKey) + '"' + open + '>' +
                '<summary class="spec-inline-toggle">' +
                '<span class="when-closed">' + escapeHtml(translate('show_more', 'Show more')) + ' · ' + escapeHtml(moreLabel) + '</span>' +
                '<span class="when-open">' + escapeHtml(translate('collapse', 'Collapse')) + '</span>' +
                '</summary>' +
                fullList +
                '</details>';
        }

        function renderSpecMiniTimeline(relatedChanges) {
            if (!relatedChanges.length) {
                return '<p>' + escapeHtml(translate('spec_unlinked', 'No linked change')) + '</p>';
            }
            const sorted = relatedChanges.slice().sort(function(a, b) {
                const aKey = a.timeline && a.timeline.sort_at ? a.timeline.sort_at : '';
                const bKey = b.timeline && b.timeline.sort_at ? b.timeline.sort_at : '';
                if (aKey === bKey) {
                    return String(a.name || '').localeCompare(String(b.name || ''));
                }
                if (!aKey) {
                    return 1;
                }
                if (!bKey) {
                    return -1;
                }
                return aKey > bKey ? 1 : -1;
            });
            return '<div class="spec-mini-timeline">' + sorted.map(function(change) {
                const dateLabel = (change.timeline && change.timeline.display_at) || translate('timeline_unknown_date', 'Unknown date');
                return '<div class="spec-mini-item ' + escapeHtml(change.status || '') + '">' +
                    '<div class="spec-mini-date">' + escapeHtml(dateLabel) + '</div>' +
                    '<div class="spec-mini-marker"></div>' +
                    '<button type="button" class="spec-mini-link jump-to-change" data-change-key="' + escapeHtml(change.change_key || '') + '">' +
                    '<div class="spec-mini-title">' + escapeHtml(change.name) + '</div>' +
                    '<div class="spec-mini-meta"><span>' + escapeHtml(getStatusText(change.status)) + '</span><span>' + (change.completion_percentage || 0) + '%</span></div>' +
                    '</button>' +
                    '</div>';
            }).join('') + '</div>';
        }

        function renderRelatedChangesWithToggle(relatedChanges, sectionKey) {
            if (!relatedChanges.length) {
                return '<p>' + escapeHtml(translate('spec_unlinked', 'No linked change')) + '</p>';
            }
            const previewCount = 3;
            const previewItems = relatedChanges.slice(0, previewCount);
            const remainingItems = relatedChanges.slice(previewCount);
            const renderRelatedChange = function(change) {
                return '<button type="button" class="spec-related-change jump-to-change" data-change-key="' + escapeHtml(change.change_key || '') + '">' +
                    '<div><div class="change-name">' + escapeHtml(change.name) + '</div><div class="change-meta">' + escapeHtml(getStatusText(change.status)) + '</div></div>' +
                    '<span class="status-badge ' + change.status + '">' + (change.completion_percentage || 0) + '%</span>' +
                    '</button>';
            };
            let html = previewItems.map(renderRelatedChange).join('');
            if (!remainingItems.length) {
                return html;
            }
            const open = isSpecSectionOpen(sectionKey) ? ' open' : '';
            html += '<details class="spec-inline-details" data-inline-key="' + escapeHtml(sectionKey) + '"' + open + '>' +
                '<summary class="spec-inline-toggle">' +
                '<span class="when-closed">' + escapeHtml(translate('show_more', 'Show more')) + ' · ' + remainingItems.length + ' ' + escapeHtml(translate('related_changes', 'Related Changes')) + '</span>' +
                '<span class="when-open">' + escapeHtml(translate('collapse', 'Collapse')) + '</span>' +
                '</summary>' +
                remainingItems.map(renderRelatedChange).join('') +
                '</details>';
            return html;
        }

        function renderSpecRequirements(spec) {
            const requirements = spec.requirement_titles || [];
            const scenarios = spec.scenario_titles || [];
            const relatedChanges = spec.related_changes || [];
            const summaryText = spec.summary || translate('spec_description', 'Project specifications');
            const requirementList = renderSpecListWithToggle(
                requirements,
                translate('no_specs', 'No specifications found'),
                'requirements',
                spec.id + ':requirements',
            );
            const scenarioList = renderSpecListWithToggle(
                scenarios,
                translate('timeline_empty', 'No timeline events'),
                'scenarios',
                spec.id + ':scenarios',
            );
            const relatedChangeList = renderRelatedChangesWithToggle(relatedChanges, spec.id + ':related_changes');
            const miniTimeline = renderSpecMiniTimeline(relatedChanges);
            return '<div class="spec-detail-grid">' +
                '<div class="spec-detail-block"><h4>' + escapeHtml(translate('spec_summary', 'Summary')) + '</h4><p>' + escapeHtml(summaryText) + '</p></div>' +
                '<div class="spec-detail-block"><h4>' + escapeHtml(translate('requirements', 'Requirements')) + '</h4>' + requirementList + '</div>' +
                '<div class="spec-detail-block"><h4>' + escapeHtml(translate('scenarios', 'Scenarios')) + '</h4>' + scenarioList + '</div>' +
                '<div class="spec-detail-block"><h4>' + escapeHtml(translate('spec_timeline', 'Spec Timeline')) + '</h4>' + miniTimeline + '</div>' +
                '<div class="spec-detail-block"><h4>' + escapeHtml(translate('related_changes', 'Related Changes')) + '</h4>' + relatedChangeList + '</div>' +
                '<div class="spec-detail-block"><h4>' + escapeHtml(translate('spec_file', 'Spec File')) + '</h4><p><a class="spec-file-link" href="file:///' + encodeURI((spec.path || '').replace(/^\/+/, '')) + '" target="_blank" rel="noopener">' + escapeHtml(spec.path || '') + '</a></p></div>' +
                '</div>';
        }

        function renderSpecCard(spec) {
            const implementation = spec.implementation || {};
            const progress = implementation.completion_percentage == null ? 0 : implementation.completion_percentage;
            const docKind = spec.status_kind || 'documented';
            const implKind = implementation.bucket || 'unlinked';
            const open = getSpecCardOpen(spec.id) ? ' open' : '';
            const specHref = 'file:///' + encodeURI((spec.path || '').replace(/^\/+/, ''));
            const copyLabel = window.reportState.copiedSpecId === spec.id
                ? translate('copied', 'Copied!')
                : translate('copy_link', 'Copy Link');
            return '<details class="spec-card" data-spec-id="' + escapeHtml(spec.id || '') + '"' + open + '>' +
                '<summary class="spec-summary">' +
                '<div class="spec-summary-top">' +
                '<div class="spec-summary-main">' +
                '<div class="spec-title-row">' +
                '<div><div class="spec-title">' + escapeHtml(spec.title || spec.id) + '</div><div class="spec-subtitle">' + escapeHtml(spec.summary || translate('spec_description', 'Project specifications')) + '</div></div>' +
                '<span class="spec-doc-badge ' + docKind + '">' + escapeHtml(spec.status_text || docKind) + '</span>' +
                '</div>' +
                '</div>' +
                '<div class="spec-summary-actions">' +
                '<a class="spec-primary-btn" href="' + specHref + '" target="_blank" rel="noopener" onclick="event.stopPropagation()">' + escapeHtml(translate('open_spec_file', 'Open spec.md')) + '</a>' +
                '<button type="button" class="spec-secondary-btn copy-spec-link" data-spec-id="' + escapeHtml(spec.id || '') + '">' + escapeHtml(copyLabel) + '</button>' +
                '<span class="spec-caret">›</span>' +
                '</div>' +
                '</div>' +
                '<div class="spec-chip-row">' +
                '<span class="spec-chip">' + (spec.requirement_count || 0) + ' ' + escapeHtml(translate('requirements', 'Requirements')) + '</span>' +
                '<span class="spec-chip">' + (spec.scenario_count || 0) + ' ' + escapeHtml(translate('scenarios', 'Scenarios')) + '</span>' +
                '<span class="spec-chip">' + ((spec.related_changes || []).length || 0) + ' ' + escapeHtml(translate('related_changes', 'Related Changes')) + '</span>' +
                '<span class="spec-impl-badge ' + implKind + '">' + escapeHtml(getSpecImplementationBucketLabel(implKind)) + '</span>' +
                '</div>' +
                '<div class="spec-progress">' +
                '<div class="spec-progress-meta"><span class="spec-progress-label">' + escapeHtml(translate('implementation_progress', 'Implementation Progress')) + '</span><span class="spec-progress-value"><span class="spec-progress-target">' + escapeHtml(getSpecImplementationSubtitle(spec)) + '</span><span class="spec-progress-percent">' + escapeHtml(getSpecImplementationPercent(spec)) + '</span></span></div>' +
                '<div class="spec-progress-bar"><div class="spec-progress-fill ' + implKind + '" style="width: ' + progress + '%"></div></div>' +
                '</div>' +
                '</summary>' +
                '<div class="spec-body">' + renderSpecRequirements(spec) + '</div>' +
                '</details>';
        }

        function renderSpecsView() {
            const data = window.reportState.data;
            const container = document.getElementById('specs-list-container');
            if (!container || !data) {
                return;
            }
            if (!Array.isArray(data.specs)) {
                container.innerHTML = '<div class="empty-state">Loading report data...</div>';
                return;
            }
            const specSummary = data.spec_summary || {};
            setText('specFilterAllCount', specSummary.total_count || 0);
            setText('specFilterActiveCount', specSummary.active_count || 0);
            setText('specFilterArchivedCount', specSummary.archived_count || 0);
            setText('specFilterCompletedCount', specSummary.completed_count || 0);
            setText('specFilterUnlinkedCount', specSummary.unlinked_count || 0);

            const filter = window.reportState.specFilter || 'all';
            const specs = (data.specs || []).filter(function(spec) {
                if (filter === 'all') {
                    return true;
                }
                return (spec.implementation && spec.implementation.bucket) === filter;
            });
            if (!specs.length) {
                container.innerHTML = '<div class="empty-state">' + escapeHtml(translate('no_specs', 'No specifications found')) + '</div>';
                return;
            }
            container.innerHTML = specs.map(renderSpecCard).join('');
            focusRenderedSpec();
        }

        function setSpecFilter(filter, evt) {
            const options = arguments[2] || {};
            if (evt) {
                evt.preventDefault();
                evt.stopPropagation();
            }
            window.reportState.specFilter = filter;
            if (!options.preserveSelection) {
                window.reportState.selectedSpecId = '';
            }
            document.querySelectorAll('.spec-filter-btn').forEach(function(btn) { btn.classList.remove('active'); });
            document.querySelectorAll('.spec-filter-btn[data-spec-filter="' + filter + '"]').forEach(function(btn) { btn.classList.add('active'); });
            renderSpecsView();
            if (options.syncHash !== false) {
                updateHashFromState();
            }
        }

        function renderTreeTaskEntry(task) {
            const completed = task.status === 'completed';
            const taskClass = completed ? 'completed' : 'pending';
            const taskIcon = completed ? '✓' : '';
            const taskNumber = task.number ? '<strong>' + escapeHtml(task.number) + '</strong> ' : '';
            return '<div class="tree-task-entry">' +
                '<span class="tree-task-icon ' + taskClass + '">' + taskIcon + '</span>' +
                '<span class="tree-task-text">' + taskNumber + escapeHtml(task.description) + '</span>' +
                '</div>';
        }

        function renderTreeSectionNode(section, index) {
            const sectionName = section.name || translate('tree_uncategorized', 'Uncategorized');
            const open = index === 0 ? ' open' : '';
            const tasks = section.tasks || [];
            return '<div class="tree-section-node">' +
                '<details class="tree-section-details"' + open + '>' +
                '<summary class="tree-section-summary">' +
                '<div><div class="tree-section-title">' + escapeHtml(sectionName) + '</div><div class="tree-section-meta">' + (section.completed_task_count || 0) + '/' + (section.task_count || 0) + ' ' + escapeHtml(translate('tasks', 'Tasks')) + '</div></div>' +
                '<span class="tree-count-badge">' + (section.task_count || 0) + '</span>' +
                '</summary>' +
                '<div class="tree-section-body">' +
                tasks.map(renderTreeTaskEntry).join('') +
                '</div>' +
                '</details>' +
                '</div>';
        }

        function renderTreeChangeNode(change, index) {
            const statusClass = change.status || 'not_started';
            const statusText = getStatusText(statusClass);
            const statusIcon = getStatusIcon(statusClass);
            const sections = change.sections || [];
            const open = change.kind === 'active' && index === 0 ? ' open' : '';
            const sectionsHtml = sections.length
                ? '<div class="tree-section-list">' + sections.map(renderTreeSectionNode).join('') + '</div>'
                : '<div class="empty-state">' + escapeHtml(translate('no_tasks', 'No tasks')) + '</div>';
            return '<div class="tree-change-node">' +
                '<details class="tree-change-details"' + open + '>' +
                '<summary class="tree-change-summary">' +
                '<div><div class="tree-change-title">' + escapeHtml(change.name) + '</div><div class="tree-change-meta">' + (change.completed_task_count || 0) + '/' + (change.task_count || 0) + ' · ' + (change.completion_percentage || 0) + '%</div></div>' +
                '<span class="status-badge ' + statusClass + '">' + statusIcon + ' ' + escapeHtml(statusText) + '</span>' +
                '</summary>' +
                '<div class="tree-change-body">' + sectionsHtml + '</div>' +
                '</details>' +
                '</div>';
        }

        function renderTreeBranch(changes, label, emptyText) {
            const branchBody = changes.length
                ? changes.map(renderTreeChangeNode).join('')
                : '<div class="empty-state">' + escapeHtml(emptyText) + '</div>';
            return '<div class="tree-branch-card">' +
                '<div class="tree-branch-header">' +
                '<div class="tree-branch-title">' + escapeHtml(label) + '</div>' +
                '<span class="tree-count-badge">' + changes.length + '</span>' +
                '</div>' +
                branchBody +
                '</div>';
        }

        function renderTreeView() {
            const data = window.reportState.data;
            const container = document.getElementById('tree-view-container');
            if (!container || !data) {
                return;
            }
            if (!Array.isArray(data.active_changes) || !Array.isArray(data.archived_changes)) {
                container.innerHTML = '<div class="empty-state">Loading report data...</div>';
                return;
            }
            const summary = data.summary || {};
            if (!(summary.total_changes || 0)) {
                container.innerHTML = '<div class="empty-state">' + escapeHtml(translate('tree_empty', 'No changes to visualize')) + '</div>';
                return;
            }
            container.innerHTML = '<div class="tree-board">' +
                '<div class="tree-root-card">' +
                '<div class="tree-root-title">' +
                '<div><div class="tree-root-name">' + escapeHtml(data.project_name || 'OpenSpec Project') + '</div><div class="tree-root-meta">' + escapeHtml(data.project_path || '') + '</div></div>' +
                '<span class="tree-count-badge">' + (summary.total_changes || 0) + ' ' + escapeHtml(translate('all_changes', 'All Changes')) + '</span>' +
                '</div>' +
                '<div class="tree-root-meta">' + (summary.completed_tasks || 0) + '/' + (summary.total_tasks || 0) + ' ' + escapeHtml(translate('tasks', 'Tasks')) + ' · ' + (summary.overall_percentage || 0) + '%</div>' +
                '</div>' +
                '<div class="tree-columns">' +
                renderTreeBranch(data.active_changes || [], translate('active_changes', 'Active Changes'), translate('no_active_changes', 'No active changes')) +
                renderTreeBranch(data.archived_changes || [], translate('archived_changes', 'Archived Changes'), translate('no_archived_changes', 'No archived changes')) +
                '</div>' +
                '</div>';
        }

        function getTimelineSourceLabel(timeline) {
            if (!timeline) {
                return translate('timeline_unknown_date', 'Unknown date');
            }
            if (timeline.source === 'name') {
                return translate('timeline_date_from_name', 'Date from change name');
            }
            if (timeline.source === 'filesystem') {
                return translate('timeline_last_updated', 'Last updated');
            }
            return translate('timeline_unknown_date', 'Unknown date');
        }

        function renderTimelineTaskPreview(change) {
            const tasks = (change.tasks || []).slice(0, 3);
            if (!tasks.length) {
                return '<div class="empty-state">' + escapeHtml(translate('no_tasks', 'No tasks')) + '</div>';
            }
            const rows = tasks.map(function(task) {
                const completed = task.status === 'completed';
                const taskClass = completed ? 'completed' : 'pending';
                const taskIcon = completed ? '✓' : '';
                const taskNumber = task.number ? '<strong>' + escapeHtml(task.number) + '</strong> ' : '';
                return '<div class="timeline-task-row">' +
                    '<span class="tree-task-icon ' + taskClass + '">' + taskIcon + '</span>' +
                    '<span>' + taskNumber + escapeHtml(task.description) + '</span>' +
                    '</div>';
            }).join('');
            const remaining = Math.max((change.task_count || 0) - tasks.length, 0);
            const more = remaining > 0
                ? '<div class="timeline-more">+' + remaining + ' ' + escapeHtml(translate('tasks', 'Tasks')) + '</div>'
                : '';
            return '<div class="timeline-task-preview">' + rows + more + '</div>';
        }

        function renderTimelineView() {
            const data = window.reportState.data;
            const container = document.getElementById('timeline-container');
            if (!container || !data) {
                return;
            }
            if (!Array.isArray(data.active_changes) || !Array.isArray(data.archived_changes)) {
                container.innerHTML = '<div class="empty-state">Loading report data...</div>';
                return;
            }
            const timeline = (data.active_changes || []).concat(data.archived_changes || []).slice().sort(function(a, b) {
                const aKey = a.timeline && a.timeline.sort_at ? a.timeline.sort_at : '';
                const bKey = b.timeline && b.timeline.sort_at ? b.timeline.sort_at : '';
                if (aKey === bKey) {
                    return String(b.name || '').localeCompare(String(a.name || ''));
                }
                if (!aKey) {
                    return 1;
                }
                if (!bKey) {
                    return -1;
                }
                return aKey < bKey ? 1 : -1;
            });
            if (!timeline.length) {
                container.innerHTML = '<div class="empty-state">' + escapeHtml(translate('timeline_empty', 'No timeline events')) + '</div>';
                return;
            }
            container.innerHTML = '<div class="timeline-list">' + timeline.map(function(change, index) {
                const statusClass = change.status || 'not_started';
                const statusText = getStatusText(statusClass);
                const statusIcon = getStatusIcon(statusClass);
                const kindLabel = change.kind === 'archived'
                    ? translate('archived_changes', 'Archived Changes')
                    : translate('active_changes', 'Active Changes');
                const timelineMeta = change.timeline || {};
                const dateLabel = timelineMeta.display_at || translate('timeline_unknown_date', 'Unknown date');
                const sourceLabel = getTimelineSourceLabel(timelineMeta);
                const open = index === 0 ? ' open' : '';
                const linkedSpecs = (change.linked_specs || []).length
                    ? '<div class="spec-chip-row">' + change.linked_specs.map(function(spec) {
                        return '<button type="button" class="spec-chip link-chip jump-to-spec" data-spec-id="' + escapeHtml(spec.id) + '">' + escapeHtml(spec.title) + '</button>';
                    }).join('') + '</div>'
                    : '';
                return '<details class="timeline-item ' + statusClass + '"' + open + '>' +
                    '<div class="timeline-card">' +
                    '<summary class="timeline-summary">' +
                    '<div>' +
                    '<div class="timeline-date">' + escapeHtml(dateLabel) + '</div>' +
                    '<div class="timeline-title">' + escapeHtml(change.name) + '</div>' +
                    '<div class="timeline-meta">' +
                    '<span class="timeline-kind-badge">' + escapeHtml(kindLabel) + '</span>' +
                    '<span class="status-badge ' + statusClass + '">' + statusIcon + ' ' + escapeHtml(statusText) + '</span>' +
                    '<span class="timeline-source-badge">' + escapeHtml(sourceLabel) + '</span>' +
                    '</div>' +
                    '</div>' +
                    '<span class="tree-count-badge">' + (change.completion_percentage || 0) + '%</span>' +
                    '</summary>' +
                    '<div class="timeline-body">' +
                    '<div class="timeline-stats">' +
                    '<span>' + (change.completed_task_count || 0) + '/' + (change.task_count || 0) + ' ' + escapeHtml(translate('tasks', 'Tasks')) + '</span>' +
                    '<span>' + escapeHtml(translate('progress', 'Progress')) + ': ' + (change.completion_percentage || 0) + '%</span>' +
                    '</div>' +
                    linkedSpecs +
                    '<div class="spec-action-row"><button type="button" class="action-btn jump-to-change" data-change-key="' + escapeHtml(change.change_key || '') + '">' + escapeHtml(translate('view_change', 'View Change')) + '</button></div>' +
                    renderTimelineTaskPreview(change) +
                    '</div>' +
                    '</div>' +
                    '</details>';
            }).join('') + '</div>';
        }

        function renderDashboard() {
            renderSummary();
            renderChanges();
            renderTreeView();
            renderTimelineView();
            renderSpecsView();
            renderConfig();
        }

        async function showTab(tab, evt) {
            const options = arguments[2] || {};
            if (evt) {
                evt.preventDefault();
                evt.stopPropagation();
            }
            window.reportState.tab = tab;
            if (!options.preserveSelection) {
                window.reportState.selectedSpecId = '';
                window.reportState.selectedChangeKey = '';
            }
            const sections = ['section-specs', 'section-config', 'section-changes', 'section-tree', 'section-timeline'];
            sections.forEach(id => {
                const el = document.getElementById(id);
                if (el) el.style.display = 'none';
            });
            if (tab === 'specs') {
                await ensureDataParts(['specs']);
            } else if (tab === 'active') {
                await ensureDataParts(['active_changes']);
            } else if (tab === 'archived') {
                await ensureDataParts(['archived_changes']);
            } else if (tab === 'tree' || tab === 'timeline' || tab === 'all') {
                await ensureDataParts(['active_changes', 'archived_changes']);
            }
            if (tab === 'specs') {
                document.getElementById('section-specs').style.display = 'block';
                renderSpecsView();
            } else if (tab === 'config') {
                document.getElementById('section-config').style.display = 'block';
            } else if (tab === 'tree') {
                document.getElementById('section-tree').style.display = 'block';
                renderTreeView();
            } else if (tab === 'timeline') {
                document.getElementById('section-timeline').style.display = 'block';
                renderTimelineView();
            } else {
                document.getElementById('section-changes').style.display = 'block';
                renderChanges();
            }
            document.querySelectorAll('.nav-item').forEach(function(item) { item.classList.remove('active'); });
            document.querySelectorAll('.tab-btn').forEach(function(btn) { btn.classList.remove('active'); });
            document.querySelectorAll('.nav-item[data-tab="' + tab + '"]').forEach(function(el) { el.classList.add('active'); });
            document.querySelectorAll('.tab-btn[data-tab="' + tab + '"]').forEach(function(el) { el.classList.add('active'); });
            if (options.syncHash !== false) {
                updateHashFromState();
            }
        }

        function toggleDetails(id) {
            var details = document.getElementById('details-' + id);
            if (details) {
                details.classList.toggle('show');
            }
        }

        function switchLang(lang) {
            if (lang && lang !== window.currentLang) {
                window.currentLang = lang;
                applyTranslations(lang);
                renderDashboard();
                showTab(window.reportState.tab, null);
            }
        }

        document.addEventListener('click', function(evt) {
            const copyTrigger = evt.target.closest('.copy-spec-link');
            if (copyTrigger) {
                evt.preventDefault();
                evt.stopPropagation();
                copySpecLink(copyTrigger.getAttribute('data-spec-id')).catch(function(error) {
                    console.warn('Failed to copy spec link.', error);
                });
                return;
            }
            const changeTrigger = evt.target.closest('.jump-to-change');
            if (changeTrigger) {
                evt.preventDefault();
                evt.stopPropagation();
                jumpToChange(changeTrigger.getAttribute('data-change-key'));
                return;
            }
            const specTrigger = evt.target.closest('.jump-to-spec');
            if (specTrigger) {
                evt.preventDefault();
                evt.stopPropagation();
                jumpToSpec(specTrigger.getAttribute('data-spec-id'));
            }
        });

        document.addEventListener('toggle', function(evt) {
            const specCard = evt.target.closest('.spec-card[data-spec-id]');
            if (specCard && evt.target === specCard) {
                const specId = specCard.getAttribute('data-spec-id');
                window.reportState.specUiState.cards[specId] = specCard.open;
                saveSpecUiState();
                return;
            }
            const inlineDetails = evt.target.closest('.spec-inline-details[data-inline-key]');
            if (inlineDetails && evt.target === inlineDetails) {
                const inlineKey = inlineDetails.getAttribute('data-inline-key');
                window.reportState.specUiState.sections[inlineKey] = inlineDetails.open;
                saveSpecUiState();
            }
        }, true);

        window.addEventListener('hashchange', function() {
            if (!window.reportState.data) {
                return;
            }
            restoreStateFromHash().catch(function(error) {
                console.warn('Failed to restore state from hash.', error);
            });
        });

        async function loadReportData() {
            await loadDataPart('summary');
            return window.reportState.data;
        }

        document.addEventListener('DOMContentLoaded', function() {
            var particlesContainer = document.getElementById('particles');
            if (particlesContainer) {
                for (var i = 0; i < 50; i++) {
                    var particle = document.createElement('div');
                    particle.className = 'particle';
                    particle.style.left = Math.random() * 100 + '%';
                    particle.style.animationDelay = Math.random() * 15 + 's';
                    particlesContainer.appendChild(particle);
                }
            }
            syncThemeIcon();
            loadSpecUiState();
            applyTranslations(window.currentLang);
            loadReportData().then(function(data) {
                if (!data) {
                    return;
                }
                renderDashboard();
                restoreStateFromHash().catch(function(error) {
                    console.warn('Failed to restore state after initial data load.', error);
                });
            });
        });
