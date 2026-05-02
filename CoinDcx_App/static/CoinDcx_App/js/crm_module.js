(function () {
        const configEl = document.getElementById("crm-module-config");
        const config = configEl ? JSON.parse(configEl.textContent) : {};
        const module = config.module || "";
        const method = config.method || document.body.dataset.moduleMethod || "";
        const basePath = config.basePath || document.body.dataset.modulePath || "";
        const userId = config.userId || document.body.dataset.crmUser || "";
        const crmSlug = config.crmSlug || "public";
        let quickOrderMarkets = [];
        let symbolOverlayIndex = -1;
        // Type card selector
        window.selectType = function (val) {
            document.querySelectorAll('.type-card').forEach(c => c.classList.remove('active'));
            document.querySelector('[data-val="' + val + '"]').classList.add('active');
            document.getElementById('trading_type').value = val;
            const lf = document.getElementById('leverage-field');
            const sd = document.getElementById('side');
            const shortBtn = document.querySelector('[data-side="short"]');

            const runBtn = document.getElementById('run-btn');
            const runBtnText = document.getElementById('run-btn-text');
            const tradePreview = document.getElementById('trade-preview');
            const marginLabel = document.getElementById('preview-margin-label');
            const tradingPanel = document.querySelector('.trading-panel');

            if (runBtn && module === 'position-open') {
                runBtn.classList.remove('btn-primary', 'trade-spot', 'trade-margin', 'trade-futures');
                runBtn.classList.add('trade-' + val);
                if (runBtnText) {
                    runBtnText.textContent = val === 'spot' ? 'Execute Spot Trade' :
                                             val === 'margin' ? 'Execute Margin Trade' : 'Execute Futures Trade';
                }
            }

            if (tradePreview && module === 'position-open') {
                tradePreview.classList.remove('preview-spot', 'preview-margin', 'preview-futures');
                tradePreview.classList.add('preview-' + val);
            }

            if (tradingPanel && module === 'position-open') {
                tradingPanel.classList.remove('panel-spot', 'panel-margin', 'panel-futures');
                tradingPanel.classList.add('panel-' + val);
            }

            if (marginLabel) {
                marginLabel.textContent = val === 'spot' ? 'Capital Req.' : 'Margin Used';
            }

            if (val === 'spot') {
                if (lf) lf.style.display = 'none';
                if (sd) { sd.value = 'long'; selectSide('long'); }
                if (shortBtn) { shortBtn.disabled = true; shortBtn.style.opacity = '.4'; }
            } else {
                if (lf) lf.style.display = '';
                if (shortBtn) { shortBtn.disabled = false; shortBtn.style.opacity = ''; }
            }
            updatePreview();
        };
        if (document.querySelector('.type-card')) selectType('margin');

        // Direction selector
        window.selectSide = function (side) {
            document.querySelectorAll('.dir-btn').forEach(b => b.classList.remove('active'));
            const btn = document.querySelector('[data-side="' + side + '"]');
            if (btn) { btn.classList.add('active'); }
            const inp = document.getElementById('side');
            if (inp) inp.value = side;
        };

        // Trade preview
        function updatePreview() {
            const qtyEl = document.getElementById('quantity');
            const levEl = document.getElementById('leverage');
            const previewSize = document.getElementById('prev-size');
            const previewMrg = document.getElementById('prev-margin');
            const priceEl = document.getElementById('price');
            if (!qtyEl || !previewSize) return;
            const qty = parseFloat(qtyEl.value) || 0;
            const lev = parseFloat(levEl ? levEl.value : 1) || 1;
            const type = (document.getElementById('trading_type') || {}).value || 'spot';
            const l = type === 'spot' ? 1 : lev;
            const px = parseFloat(priceEl && priceEl.value ? priceEl.value : 0) || 0;
            const notional = qty * px;
            const margin = l > 0 ? notional / l : 0;
            previewSize.textContent = '$' + notional.toLocaleString('en', { maximumFractionDigits: 2 }) + ' USDT';
            previewMrg.textContent = '$' + margin.toLocaleString('en', { maximumFractionDigits: 2 }) + ' USDT';
        }
        ['quantity', 'leverage', 'price'].forEach(id => { const el = document.getElementById(id); if (el) el.addEventListener('input', updatePreview); });
        updatePreview();

        // Build payload
        function buildPayload() {
            if (module === 'position-open') {
                const type = document.getElementById('trading_type').value;
                const symbol = document.getElementById('symbol').value;
                const side = document.getElementById('side').value;
                const qty = document.getElementById('quantity').value;
                const lev = document.getElementById('leverage').value;

                if (!symbol) throw new Error("Please select a symbol.");
                if (!side) throw new Error("Please select a direction (Long or Short).");
                if (!qty) throw new Error("Please enter a valid quantity.");
                if (parseFloat(qty) <= 0) throw new Error("Quantity must be greater than 0.");
                if (type !== 'spot' && !lev) throw new Error("Please select a leverage multiplier.");

                return {
                    symbol: symbol,
                    side: side,
                    quantity: qty,
                    leverage: type === 'spot' ? '1' : lev,
                };
            }
            if (module === 'position-close') {
                const posId = document.getElementById('position_id').value;
                if (!posId) throw new Error("Please enter a Position ID.");
                return { position_id: parseInt(posId) };
            }
            return null;
        }

        function getPath() {
            if (module === 'position-open') {
                const type = document.getElementById('trading_type').value;
                return '/api/trade/' + type;
            }
            return basePath;
        }

        window.runAction = async function () {
            const terminal = document.getElementById('terminal');
            terminal.style.color = '';
            terminal.textContent = '⟳ Processing request…';
            const btn = document.getElementById('run-btn');
            btn.disabled = true;

            let payload;
            try {
                payload = buildPayload();
            } catch (err) {
                terminal.style.color = 'var(--red)';
                terminal.textContent = '✗ Validation Error\n\n' + err.message;
                btn.disabled = false;
                return;
            }

            const headers = { 'X-User-Id': userId, 'X-CRM-Slug': crmSlug };
            const opts = { method: method, headers: headers };
            if (payload) { headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(payload); }
            try {
                const resp = await fetch(getPath(), opts);
                const data = await resp.json();
                if (data.status === 'ok') {
                    terminal.style.color = 'var(--green)';
                    terminal.textContent = formatSuccess(data);
                    if (module === 'position-open') {
                        loadWorkspaceData();
                    }
                } else {
                    terminal.style.color = 'var(--red)';
                    terminal.textContent = '✗ FAILED\n\n' + (data.message || JSON.stringify(data, null, 2));
                }
            } catch (e) {
                terminal.style.color = 'var(--red)';
                terminal.textContent = '✗ Network error: ' + e.message;
            }
            btn.disabled = false;
        };

        function formatSuccess(d) {
            let out = '✓ SUCCESS\n\n';
            if (d.balance !== undefined)
                out += 'Balance       : $' + d.balance + '\nAvailable     : $' + d.available_balance + '\nLocked Margin : $' + d.locked_balance;
            else if (d.position_id !== undefined)
                out += 'Position ID   : #' + d.position_id + '\nEntry Price   : $' + d.entry_price + '\nLiq. Price    : $' + d.liquidation_price;
            else if (d.realized_pnl !== undefined)
                out += 'Position Closed\nRealized PnL  : $' + d.realized_pnl;
            else if (d.positions !== undefined) {
                if (!d.positions.length) { out += 'No open positions.'; return out; }
                out += d.positions.map(p => `[#${p.id}] ${p.symbol.toUpperCase()} ${p.trading_type.toUpperCase()} ${p.side.toUpperCase()} | Entry $${p.entry_price} | Qty ${p.quantity} | ${p.leverage}x`).join('\n');
            } else out += JSON.stringify(d, null, 2);
            return out;
        }

        async function loadQuickOrderMarkets() {
            if (module !== 'position-open') return;
            const symbolInput = document.getElementById('symbol');
            const priceSelect = document.getElementById('price');
            if (!symbolInput) return;
            try {
                const resp = await fetch('/api/markets');
                const data = await resp.json();
                const markets = data.markets || [];
                if (!markets.length) return;
                quickOrderMarkets = markets;
                renderQuickOrderSymbols();
                symbolInput.value = '';
                updateQuickOrderPrice();
            } catch (e) {
                quickOrderMarkets = [];
                renderQuickOrderSymbols();
                symbolInput.value = '';
                if (priceSelect) {
                    priceSelect.innerHTML = '<option value="">Price unavailable</option>';
                }
            }
        }

        function formatMarketPrice(value) {
            const price = Number(value);
            if (!Number.isFinite(price)) return 'Price unavailable';
            if (price >= 1000) return price.toLocaleString(undefined, { maximumFractionDigits: 2 });
            if (price >= 1) return price.toFixed(2);
            return price.toFixed(6).replace(/0+$/, '').replace(/\.$/, '');
        }

        function renderQuickOrderSymbols() {
            const symbolInput = document.getElementById('symbol');
            const list = document.getElementById('symbol-overlay-list');
            const head = document.getElementById('symbol-overlay-head');
            if (!symbolInput || !list) return;

            const query = (symbolInput.value || '').trim().toUpperCase();
            const visibleMarkets = quickOrderMarkets.filter(m => !query || m.symbol.toUpperCase().includes(query));
            const sliced = visibleMarkets;
            if (head) {
                head.textContent = query
                    ? `Markets · ${visibleMarkets.length} match${visibleMarkets.length === 1 ? '' : 'es'}`
                    : `Markets · ${visibleMarkets.length} pairs`;
            }
            if (!sliced.length) {
                symbolOverlayIndex = -1;
                list.innerHTML = '<div class="symbol-empty">No symbols found</div>';
                return;
            }
            if (symbolOverlayIndex >= sliced.length) symbolOverlayIndex = 0;
            list.innerHTML = sliced.map((m, idx) => {
                const symbol = String(m.symbol || '').toUpperCase();
                const base = symbol.endsWith('USDT') ? 'USDT'
                    : symbol.endsWith('USDC') ? 'USDC'
                    : symbol.endsWith('TRY') ? 'TRY'
                    : symbol.endsWith('USD') ? 'USD'
                    : '';
                const liveMarket = liveMarkets[symbol];
                const displayPrice = formatMarketPrice(liveMarket?.last_price ?? m.last_price);
                return `<div class="symbol-option ${idx === symbolOverlayIndex ? 'active' : ''}" data-symbol="${symbol}">
                    <span class="symbol-option-main">
                        <span>${symbol}</span>
                        <span class="symbol-option-price">${displayPrice}</span>
                    </span>
                    <span class="symbol-option-base">${base || 'PAIR'}</span>
                </div>`;
            }).join('');
        }

        function openSymbolOverlay() {
            const overlay = document.getElementById('symbol-overlay');
            if (!overlay) return;
            overlay.hidden = false;
            renderQuickOrderSymbols();
        }

        function closeSymbolOverlay() {
            const overlay = document.getElementById('symbol-overlay');
            if (!overlay) return;
            overlay.hidden = true;
            symbolOverlayIndex = -1;
        }

        function setupSymbolOverlay() {
            if (module !== 'position-open') return;
            const symbolInput = document.getElementById('symbol');
            const overlay = document.getElementById('symbol-overlay');
            const list = document.getElementById('symbol-overlay-list');
            const comboWrap = document.querySelector('.pair-combo-wrap');
            if (!symbolInput || !overlay || !list || !comboWrap) return;

            symbolInput.addEventListener('focus', openSymbolOverlay);
            symbolInput.addEventListener('click', openSymbolOverlay);
            symbolInput.addEventListener('input', () => {
                symbolOverlayIndex = 0;
                openSymbolOverlay();
            });

            symbolInput.addEventListener('keydown', (e) => {
                const query = (symbolInput.value || '').trim().toUpperCase();
                const visible = quickOrderMarkets
                    .filter(m => !query || m.symbol.toUpperCase().includes(query));
                if (!visible.length) return;

                if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    symbolOverlayIndex = symbolOverlayIndex < 0 ? 0 : Math.min(symbolOverlayIndex + 1, visible.length - 1);
                    renderQuickOrderSymbols();
                } else if (e.key === 'ArrowUp') {
                    e.preventDefault();
                    symbolOverlayIndex = symbolOverlayIndex <= 0 ? 0 : symbolOverlayIndex - 1;
                    renderQuickOrderSymbols();
                } else if (e.key === 'Enter') {
                    e.preventDefault();
                    const pick = visible[symbolOverlayIndex < 0 ? 0 : symbolOverlayIndex];
                    if (pick) {
                        symbolInput.value = pick.symbol;
                        updateQuickOrderPrice();
                        symbolInput.dispatchEvent(new Event('change'));
                    }
                    closeSymbolOverlay();
                } else if (e.key === 'Escape') {
                    closeSymbolOverlay();
                }
            });

            list.addEventListener('click', (e) => {
                const option = e.target.closest('.symbol-option');
                if (!option) return;
                symbolInput.value = option.dataset.symbol || '';
                updateQuickOrderPrice();
                symbolInput.dispatchEvent(new Event('change'));
                closeSymbolOverlay();
            });

            document.addEventListener('click', (e) => {
                if (!comboWrap.contains(e.target)) closeSymbolOverlay();
            });
        }

        function updateQuickOrderPrice() {
            if (module !== 'position-open') return;
            const symbolSelect = document.getElementById('symbol');
            const priceSelect = document.getElementById('price');
            if (!symbolSelect || !priceSelect) return;
            const market = quickOrderMarkets.find(m => m.symbol === (symbolSelect.value || '').toUpperCase());
            if (!market) {
                priceSelect.innerHTML = '<option value="">Price unavailable</option>';
                return;
            }
            const price = market.last_price ?? '—';
            priceSelect.innerHTML = `<option value="${price}">Market Price · ${price}</option>`;
            symbolSelect.value = market.symbol;
        }

        loadQuickOrderMarkets();
        setupSymbolOverlay();
        const quickOrderSymbol = document.getElementById('symbol');
        if (quickOrderSymbol) {
            quickOrderSymbol.addEventListener('input', renderQuickOrderSymbols);
            quickOrderSymbol.addEventListener('change', updateQuickOrderPrice);
        }

        if (method === 'GET') window.runAction();
        
        // ═══ HTTP PRICE REFRESH FOR LIVE PRICES ═══
        let liveMarkets = {};

        async function refreshLiveMarkets() {
            try {
                const response = await fetch('/api/prices', { headers: { 'Accept': 'application/json' } });
                const data = await response.json();
                const prices = data.prices || {};
                liveMarkets = {};

                for (const [symbol, priceData] of Object.entries(prices)) {
                    if (priceData && typeof priceData === 'object' && 'price' in priceData) {
                        liveMarkets[symbol] = {
                            last_price: parseFloat(priceData.price),
                            bid_price: priceData.bid_price ? parseFloat(priceData.bid_price) : null,
                            ask_price: priceData.ask_price ? parseFloat(priceData.ask_price) : null,
                            timestamp: priceData.timestamp || null,
                        };
                    }
                }

                renderQuickOrderSymbols();
                updatePriceDropdownInReal();
                updatePreviewInReal();
            } catch (err) {
                console.log('Price refresh failed:', err);
            }
        }
        
        function updatePriceDropdownInReal() {
            if (module !== 'position-open') return;
            const symbolSelect = document.getElementById('symbol');
            const priceSelect = document.getElementById('price');
            
            if (!symbolSelect || !priceSelect) return;
            
            const symbol = symbolSelect.value;
            const market = liveMarkets[symbol];
            
            if (market) {
                const price = market.last_price.toFixed(2);
                priceSelect.innerHTML = `<option value="${market.last_price}">Market Price · ${price}</option>`;
                priceSelect.value = market.last_price;
                updateWorkspaceSnapshot(symbol, market);
                updatePreviewInReal();
            }
        }
        
        function updatePreviewInReal() {
            const symbolSelect = document.getElementById('symbol');
            if (!symbolSelect || module !== 'position-open') return;
            
            const symbol = symbolSelect.value;
            const market = liveMarkets[symbol];
            
            if (!market) {
                updatePreview();
                return;
            }
            
            const qtyEl = document.getElementById('quantity');
            const levEl = document.getElementById('leverage');
            const previewSize = document.getElementById('prev-size');
            const previewMrg = document.getElementById('prev-margin');
            
            if (!qtyEl || !previewSize) return;
            
            const qty = parseFloat(qtyEl.value) || 0;
            const lev = parseFloat(levEl ? levEl.value : 1) || 1;
            const type = (document.getElementById('trading_type') || {}).value || 'spot';
            const l = type === 'spot' ? 1 : lev;
            const px = market.last_price || 0;
            
            const notional = qty * px;
            const margin = l > 0 ? notional / l : 0;
            
            previewSize.textContent = '$' + notional.toLocaleString('en', { maximumFractionDigits: 2 }) + ' USDT';
            previewMrg.textContent = '$' + margin.toLocaleString('en', { maximumFractionDigits: 2 }) + ' USDT';
        }
        
        // Initialize polling
        if (module === 'position-open') {
            refreshLiveMarkets();
            setInterval(refreshLiveMarkets, 5000);
        }
        
        // Auto-update price dropdown when symbol changes
        const symSelectEl = document.getElementById('symbol');
        if (symSelectEl) {
            symSelectEl.removeEventListener('change', updateQuickOrderPrice);
            symSelectEl.addEventListener('change', updatePriceDropdownInReal);
        }

        function fmtMoney(value) {
            const number = Number(value || 0);
            return '$' + number.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        }

        function fmtPnl(value) {
            if (value === null || value === undefined || value === '') return '—';
            const raw = String(value).trim();
            if (!raw) return '—';
            const number = Number(raw);
            if (!Number.isFinite(number)) return raw;
            if (Object.is(number, -0) || number === 0) return '0';
            const normalized = number.toLocaleString('en-US', {
                useGrouping: false,
                minimumFractionDigits: 0,
                maximumFractionDigits: 20,
            }).replace(/0+$/, '').replace(/\.$/, '');
            return normalized || '0';
        }

        function fmtTradeStatus(status) {
            const normalized = String(status || 'closed').toLowerCase();
            const label = normalized === 'liquidated' ? 'Liquidated' : normalized === 'closed' ? 'Closed' : normalized;
            const palette = {
                closed: 'display:inline-flex;align-items:center;justify-content:center;height:28px;min-width:98px;padding:0 14px;border-radius:999px;border:1px solid rgba(239,68,68,0.22);background:rgba(239,68,68,0.08);color:#ef4444;font-size:.78rem;font-weight:700;line-height:1;white-space:nowrap;vertical-align:middle;',
                liquidated: 'display:inline-flex;align-items:center;justify-content:center;height:28px;min-width:98px;padding:0 14px;border-radius:999px;border:1px solid rgba(148,163,184,0.28);background:rgba(148,163,184,0.10);color:#64748b;font-size:.78rem;font-weight:700;line-height:1;white-space:nowrap;vertical-align:middle;',
            };
            const style = palette[normalized] || 'display:inline-flex;align-items:center;justify-content:center;height:28px;min-width:98px;padding:0 14px;border-radius:999px;border:1px solid rgba(148,163,184,0.24);background:rgba(148,163,184,0.10);color:#64748b;font-size:.78rem;font-weight:700;line-height:1;white-space:nowrap;vertical-align:middle;';
            return `<span class="status-pill status-${normalized}" style="${style}">${label}</span>`;
        }

        function fmtDateTime(value) {
            if (!value) return '—';
            return new Date(value).toLocaleString('en-IN', {
                day: '2-digit',
                month: 'short',
                hour: '2-digit',
                minute: '2-digit',
            });
        }

        function updateWorkspaceSnapshot(symbol, market) {
            if (module !== 'position-open') return;
            const priceValue = market && market.last_price != null ? fmtMoney(market.last_price) : '—';
            const bidValue = market && market.bid_price != null ? fmtMoney(market.bid_price) : priceValue;
            const askValue = market && market.ask_price != null ? fmtMoney(market.ask_price) : priceValue;
            const meta = quickOrderMarkets.find(item => item.symbol === symbol) || {};
            document.getElementById('workspace-symbol').textContent = symbol || '—';
            document.getElementById('workspace-sub').textContent = symbol ? symbol.replace('INR', ' / INR').replace('USDT', ' / USDT') : 'Market overview';
            document.getElementById('workspace-price').textContent = priceValue;
            document.getElementById('workspace-change').textContent = meta.change_24h != null ? `${meta.change_24h}%` : '—';
            document.getElementById('workspace-volume').textContent = meta.volume_24h != null ? meta.volume_24h : '—';
            document.getElementById('workspace-bid').textContent = bidValue;
            document.getElementById('workspace-ask').textContent = askValue;
        }

        async function loadWorkspaceData() {
            if (module !== 'position-list') return;
            const sharedHeaders = { 'X-User-Id': userId, 'X-CRM-Slug': crmSlug };

            try {
                const [positionsResp, ordersResp, tradesResp] = await Promise.all([
                    fetch('/api/position', { headers: sharedHeaders }),
                    fetch('/api/orders/open', { headers: sharedHeaders }),
                    fetch('/api/trades', { headers: sharedHeaders }),
                ]);
                const positionsData = await positionsResp.json();
                const ordersData = await ordersResp.json();
                const tradesData = await tradesResp.json();

                const positions = positionsData.positions || [];
                const orders = ordersData.orders || [];
                const trades = (tradesData.trades || []).filter(t => ['closed', 'liquidated'].includes(t.status));

                const lockedMargin = orders.reduce((sum, order) => sum + Number(order.capital || 0), 0);
                document.getElementById('workspace-symbol').textContent = positions.length ? `${positions.length} Live Position${positions.length === 1 ? '' : 's'}` : 'Exposure Overview';
                document.getElementById('workspace-sub').textContent = positions.length
                    ? 'Open positions currently requiring supervision'
                    : 'No active exposure. Monitor pending orders and recent settlements here.';
                document.getElementById('workspace-price').textContent = fmtMoney(lockedMargin);
                document.getElementById('workspace-change').textContent = String(positions.length);
                document.getElementById('workspace-volume').textContent = String(orders.length);
                document.getElementById('workspace-bid').textContent = fmtMoney(lockedMargin);
                document.getElementById('workspace-ask').textContent = String(trades.length);

                document.getElementById('workspace-positions-body').innerHTML = positions.length
                    ? positions.map(position => `<tr>
                        <td>#${position.id}</td>
                        <td>${position.symbol}</td>
                        <td>${position.trading_type}</td>
                        <td>${position.side}</td>
                        <td>${fmtMoney(position.entry_price)}</td>
                        <td>${Number(position.quantity).toFixed(6)}</td>
                        <td>${position.leverage}x</td>
                        <td>${fmtDateTime(position.opened_at)}</td>
                        <td>${Number(position.liquidation_price) > 0 ? fmtMoney(position.liquidation_price) : '—'}</td>
                        <td><button class="btn btn-danger btn-sm" type="button" onclick="closeWorkspacePosition(${position.id})">Close</button></td>
                    </tr>`).join('')
                    : '<tr><td colspan="10">No open positions.</td></tr>';

                document.getElementById('workspace-orders-body').innerHTML = orders.length
                    ? orders.map(order => `<tr>
                        <td>#${order.id}</td>
                        <td>${order.symbol}</td>
                        <td>${order.trading_type}</td>
                        <td>${order.order_type}</td>
                        <td>${Number(order.quantity).toFixed(6)}</td>
                        <td>${fmtMoney(order.capital)}</td>
                        <td>${order.trigger_price ? `${fmtMoney(order.price)} / ${fmtMoney(order.trigger_price)}` : (order.price ? fmtMoney(order.price) : 'Market')}</td>
                        <td>${fmtDateTime(order.created_at)}</td>
                        <td><button class="btn btn-secondary btn-sm" type="button" onclick="cancelWorkspaceOrder(${order.id})">Cancel</button></td>
                    </tr>`).join('')
                    : '<tr><td colspan="9">No open orders.</td></tr>';

                document.getElementById('workspace-history-body').innerHTML = trades.length
                    ? trades.map(trade => `<tr>
                        <td>#${trade.id}</td>
                        <td>${trade.symbol}</td>
                        <td>${trade.trading_type}</td>
                        <td>${trade.side}</td>
                        <td>${fmtTradeStatus(trade.status)}</td>
                        <td>${fmtDateTime(trade.opened_at)}</td>
                        <td>${fmtDateTime(trade.closed_at)}</td>
                        <td>${Number(trade.quantity).toFixed(6)}</td>
                        <td>${fmtPnl(trade.realized_pnl)}</td>
                    </tr>`).join('')
                    : '<tr><td colspan="9">No trade history.</td></tr>';
            } catch (error) {
                console.log('Workspace refresh failed:', error);
            }
        }

        window.closeWorkspacePosition = async function (positionId) {
            const response = await fetch('/api/position/close', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-User-Id': userId, 'X-CRM-Slug': crmSlug },
                body: JSON.stringify({ position_id: positionId }),
            });
            const data = await response.json();
            const terminal = document.getElementById('terminal');
            if (terminal) {
                terminal.style.color = data.status === 'ok' ? 'var(--green)' : 'var(--red)';
                terminal.textContent = data.status === 'ok' ? `✓ Position #${positionId} closed.` : `✗ ${data.message || 'Close failed'}`;
            }
            loadWorkspaceData();
        };

        window.cancelWorkspaceOrder = async function (orderId) {
            const response = await fetch('/api/orders/cancel', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-User-Id': userId, 'X-CRM-Slug': crmSlug },
                body: JSON.stringify({ order_id: orderId }),
            });
            const data = await response.json();
            const terminal = document.getElementById('terminal');
            if (terminal) {
                terminal.style.color = data.status === 'ok' ? 'var(--green)' : 'var(--red)';
                terminal.textContent = data.status === 'ok' ? `✓ Order #${orderId} cancelled.` : `✗ ${data.message || 'Cancel failed'}`;
            }
            loadWorkspaceData();
        };

        document.querySelectorAll('[data-workspace-tab]').forEach(button => {
            button.addEventListener('click', function () {
                document.querySelectorAll('[data-workspace-tab]').forEach(item => item.classList.remove('active'));
                document.querySelectorAll('.workspace-panel').forEach(item => item.classList.remove('active'));
                this.classList.add('active');
                document.getElementById('workspace-panel-' + this.dataset.workspaceTab).classList.add('active');
            });
        });

        if (module === 'crypto-deposit' || module === 'crypto-withdraw') {
            const isDeposit = module === 'crypto-deposit';
            let COINS = [];
            let selectedCoin = null;
            let currentPayId = null;
            let pollInterval = null;
            let selectedFiat = 'INR';
            const INR_PER_USD = parseFloat(config.inrRate) || 83;
            const coinGrid = document.getElementById('coin-grid');
            const fiatToggle = document.getElementById('crypto-fiat-toggle');
            let walletAvailableUsd = 0;

            async function loadCoins() {
                try {
                    const resp = await fetch('/api/crypto/currencies');
                    const data = await resp.json();
                    if (data.status === 'ok') {
                        COINS = data.currencies;
                        renderCoins();
                    }
                } catch (e) {
                    console.error("Failed to load coins:", e);
                }
            }

            async function loadWalletBalance() {
                try {
                    const resp = await fetch('/api/wallet', {
                        headers: { 'X-User-Id': userId, 'X-CRM-Slug': crmSlug }
                    });
                    const data = await resp.json();
                    if (data.status === 'ok') {
                        walletAvailableUsd = parseFloat(data.available_balance) || 0;
                        updateBalanceDisplay();
                    }
                } catch (e) {
                    console.error("Failed to load wallet balance:", e);
                }
            }

            function updateBalanceDisplay() {
                const balEl = document.getElementById('crypto-available-bal');
                if (!balEl) return;
                const bal = convertUsdToSelectedFiat(walletAvailableUsd);
                balEl.textContent = 'Available: ' + formatFiat(bal, selectedFiat, selectedFiat === 'INR' ? 0 : 2);
            }

            function formatFiat(value, fiat, digits) {
                const symbol = fiat === 'INR' ? '\u20B9' : '$';
                return symbol + Number(value || 0).toLocaleString('en-IN', {
                    minimumFractionDigits: digits,
                    maximumFractionDigits: digits
                });
            }

            function convertInputToUsd(value) {
                return selectedFiat === 'INR' ? value / INR_PER_USD : value;
            }

            function convertUsdToSelectedFiat(value) {
                return selectedFiat === 'INR' ? value * INR_PER_USD : value;
            }

            function syncFiatUi() {
                const prefix = document.getElementById('crypto-currency-prefix');
                const note = document.getElementById('crypto-fiat-note');
                const label = document.getElementById('preview-primary-label');
                if (prefix) prefix.textContent = selectedFiat === 'INR' ? '\u20B9' : '$';
                if (label) label.textContent = selectedFiat === 'INR' ? 'INR Value' : 'USD Value';
                if (note) {
                    note.textContent = selectedFiat === 'INR'
                        ? 'Entered in INR and converted internally to USD for processing.'
                        : 'Entered directly in USD for transfer processing.';
                }
                document.querySelectorAll('.crypto-fiat-btn').forEach(btn => {
                    btn.classList.toggle('active', btn.dataset.fiat === selectedFiat);
                });
            }

            function getCsrf() {
                const token = document.cookie.split(';').find(item => item.trim().startsWith('csrftoken='));
                return token ? token.split('=')[1] : '';
            }

            function crmHeaders() {
                return {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCsrf(),
                    'X-User-Id': userId,
                    'X-CRM-Slug': crmSlug
                };
            }

            function renderCoins() {
                if (!coinGrid) return;
                coinGrid.innerHTML = COINS.map(coin => `
                    <div class="coin-card ${selectedCoin && selectedCoin.symbol === coin.symbol ? 'selected' : ''}" data-symbol="${coin.symbol}">
                        <div class="coin-icon" style="background:${coin.color}">${coin.icon}</div>
                        <div class="coin-sym">${coin.name}</div>
                        <div class="coin-net">${coin.network}</div>
                    </div>
                `).join('');
                coinGrid.querySelectorAll('.coin-card').forEach(card => {
                    card.addEventListener('click', function () {
                        const coin = COINS.find(item => item.symbol === card.dataset.symbol);
                        if (coin) window.selectCoin(coin);
                    });
                });
            }

            window.selectCoin = function (coin) {
                selectedCoin = coin;
                const stepSub = document.getElementById('step2-sub');
                if (stepSub) stepSub.textContent = 'Selected: ' + coin.name + ' (' + coin.network + ')';
                const submitBtn = document.getElementById('crypto-submit-btn');
                if (submitBtn) submitBtn.disabled = false;
                renderCoins();
                window.updateCryptoPreview();
            };

            window.setAmt = function (inrValue, usdValue) {
                const input = document.getElementById('crypto-amount');
                if (!input) return;
                input.value = selectedFiat === 'INR' ? inrValue : usdValue;
                window.updateCryptoPreview();
            };

            window.updateCryptoPreview = function () {
                const configEl = document.getElementById('crm-module-config');
                const config = configEl ? JSON.parse(configEl.textContent) : {};
                const withdrawalFeePercent = parseFloat(config.withdrawal_fee || "0.5");
                
                // Update fee display if exists
                const feeDisplay = document.getElementById('wd-fee-display');
                if (feeDisplay) feeDisplay.textContent = withdrawalFeePercent;

                const amount = parseFloat((document.getElementById('crypto-amount') || {}).value) || 0;
                const amountUsd = convertInputToUsd(amount);
                const usdEl = document.getElementById('prev-usd');
                const cryptoEl = document.getElementById('prev-crypto');
                const netEl = document.getElementById('prev-net');
                if (usdEl) usdEl.textContent = formatFiat(amount, selectedFiat, 2);
                if (isDeposit) {
                    if (cryptoEl) cryptoEl.textContent = selectedCoin ? '~est ' + selectedCoin.symbol.toUpperCase() : '—';
                    if (netEl) netEl.textContent = selectedCoin ? selectedCoin.network : '—';
                } else {
                    const feeUsd = amountUsd * (withdrawalFeePercent / 100);
                    const netUsd = Math.max(amountUsd - feeUsd, 0);
                    if (cryptoEl) cryptoEl.textContent = formatFiat(convertUsdToSelectedFiat(feeUsd), selectedFiat, selectedFiat === 'INR' ? 0 : 2) + ' fee';
                    if (netEl) netEl.textContent = formatFiat(convertUsdToSelectedFiat(netUsd), selectedFiat, 2) + ' net';
                }
            };

            function showAddressPanel(data) {
                const panel = document.getElementById('address-panel');
                if (!panel) return;
                panel.style.display = '';
                document.getElementById('addr-pay-amount').textContent = data.pay_amount + ' ' + data.pay_currency;
                document.getElementById('addr-currency').textContent = data.pay_currency + ' on ' + (data.network || '').toUpperCase();
                document.getElementById('addr-address-text').textContent = data.pay_address;
                document.getElementById('addr-coin-warn').textContent = data.pay_currency;
                document.getElementById('addr-net-warn').textContent = (data.network || '').toUpperCase();
                panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }

            window.copyAddr = function () {
                const addr = (document.getElementById('addr-address-text') || {}).textContent || '';
                navigator.clipboard.writeText(addr.trim()).then(() => {
                    const btn = document.querySelector('.copy-btn');
                    if (!btn) return;
                    btn.textContent = 'Copied!';
                    setTimeout(() => { btn.textContent = 'Copy'; }, 1800);
                });
            };

            window.pollStatus = async function () {
                if (!currentPayId) return;
                const resp = await fetch('/api/crypto/deposit/status/' + currentPayId, { headers: { 'X-User-Id': userId, 'X-CRM-Slug': crmSlug } });
                const data = await resp.json();
                const badge = document.getElementById('dep-status-badge');
                if (badge) badge.innerHTML = '<span class="live-dot"></span>' + data.payment_status;
                if (data.payment_status === 'finished') {
                    clearInterval(pollInterval);
                    const terminal = document.getElementById('crypto-terminal');
                    if (terminal) {
                        terminal.style.color = 'var(--green)';
                        terminal.textContent = '✓ PAYMENT CONFIRMED — Wallet credited!';
                    }
                    window.loadCryptoHistory();
                }
            };

            function startPolling(paymentId) {
                clearInterval(pollInterval);
                let count = 0;
                pollInterval = setInterval(async function () {
                    count += 1;
                    if (count > 60) {
                        clearInterval(pollInterval);
                        return;
                    }
                    await window.pollStatus();
                }, 15000);
            }

            window.loadCryptoHistory = async function () {
                const container = document.getElementById('crypto-history');
                if (!container) return;
                const url = isDeposit ? '/api/crypto/deposit/history' : '/api/crypto/withdraw/history';
                try {
                    const resp = await fetch(url, { headers: { 'X-User-Id': userId, 'X-CRM-Slug': crmSlug } });
                    const data = await resp.json();
                    const items = isDeposit ? data.deposits : data.withdrawals;
                    if (!items || !items.length) {
                        container.innerHTML = '<div style="font-size:.72rem;color:var(--text3)">No records yet.</div>';
                        return;
                    }
                    const COLORS = { btc: '#f7931a', eth: '#627eea', usdt: '#26a17b', bnb: '#f3ba2f', sol: '#9945ff', xrp: '#346aa9', trx: '#ff0013' };
                    function coinColor(symbol) {
                        const key = Object.keys(COLORS).find(item => (symbol || '').toLowerCase().includes(item));
                        return key ? COLORS[key] : '#4e6380';
                    }
                    container.innerHTML = items.slice(0, 10).map(item => {
                        const symbol = item.currency || '';
                        const date = new Date(item.created_at).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
                        return `<div class="crypto-hrow">
                            <div class="dep-icon" style="background:${coinColor(symbol)}">${(symbol.charAt(0) || '?').toUpperCase()}</div>
                            <div>
                                <div style="font-size:.78rem;font-weight:600;color:var(--text)">${symbol}</div>
                                <div style="font-size:.65rem;color:var(--text3)">${date}</div>
                            </div>
                            <div style="text-align:right">
                                <div class="mono" style="font-size:.78rem;font-weight:700;color:var(--green)">${formatFiat(convertUsdToSelectedFiat(parseFloat(item.amount_usd) || 0), selectedFiat, 2)}</div>
                                ${item.network ? `<div style="font-size:.6rem;color:var(--text3)">${item.network.toUpperCase()}</div>` : ''}
                            </div>
                            <span class="status-pill status-${item.status || 'waiting'}">${item.status}</span>
                        </div>`;
                    }).join('');
                } catch (error) {
                    container.innerHTML = '<div style="font-size:.72rem;color:var(--text3)">Could not load history.</div>';
                }
            };

            window.submitCrypto = async function () {
                const terminal = document.getElementById('crypto-terminal');
                const submitBtn = document.getElementById('crypto-submit-btn');
                if (!selectedCoin) {
                    if (terminal) {
                        terminal.style.color = 'var(--red)';
                        terminal.textContent = '✗ Select a cryptocurrency first.';
                    }
                    return;
                }
                const rawAmount = parseFloat((document.getElementById('crypto-amount') || {}).value);
                const amountUsd = convertInputToUsd(rawAmount);
                if (!amountUsd || amountUsd < 1) {
                    if (terminal) {
                        terminal.style.color = 'var(--red)';
                        terminal.textContent = '✗ Minimum transfer value is ' + formatFiat(selectedFiat === 'INR' ? INR_PER_USD : 1, selectedFiat, selectedFiat === 'INR' ? 0 : 2) + '.';
                    }
                    return;
                }
                if (submitBtn) submitBtn.disabled = true;
                if (terminal) {
                    terminal.style.color = '';
                    terminal.textContent = '⟳ Contacting NOWPayments...';
                }
                try {
                    if (isDeposit) {
                        const resp = await fetch('/api/crypto/deposit/create', {
                            method: 'POST',
                            headers: crmHeaders(),
                            body: JSON.stringify({ currency: selectedCoin.symbol, amount_usd: amountUsd })
                        });
                        const data = await resp.json();
                        if (resp.ok && data.status === 'ok') {
                            currentPayId = data.payment_id;
                            showAddressPanel(data);
                            if (terminal) {
                                terminal.style.color = 'var(--green)';
                                terminal.textContent = '✓ ADDRESS GENERATED\n\nPayment ID  : ' + data.payment_id + '\nCurrency    : ' + data.pay_currency + '\nSend        : ' + data.pay_amount + ' ' + data.pay_currency + '\nNetwork     : ' + (data.network || '').toUpperCase() + '\nInput Value : ' + formatFiat(rawAmount, selectedFiat, 2) + '\nUSD Value   : $' + amountUsd.toFixed(2) + '\n\nDeposit Address:\n' + data.pay_address + '\n\nWaiting for on-chain transaction...';
                            }
                            startPolling(data.payment_id);
                            window.loadCryptoHistory();
                        } else if (terminal) {
                            terminal.style.color = 'var(--red)';
                            terminal.textContent = '✗ ' + (data.message || JSON.stringify(data));
                        }
                    } else {
                        const address = ((document.getElementById('crypto-address') || {}).value || '').trim();
                        if (!address) {
                            if (terminal) {
                                terminal.style.color = 'var(--red)';
                                terminal.textContent = '✗ Enter destination wallet address.';
                            }
                            if (submitBtn) submitBtn.disabled = false;
                            return;
                        }
                        const resp = await fetch('/api/crypto/withdraw/create', {
                            method: 'POST',
                            headers: crmHeaders(),
                            body: JSON.stringify({ currency: selectedCoin.symbol, to_address: address, amount_usd: amountUsd })
                        });
                        const data = await resp.json();
                        if (resp.ok && data.status === 'ok') {
                            if (terminal) {
                                terminal.style.color = 'var(--green)';
                                terminal.textContent = '✓ WITHDRAWAL SUBMITTED\n\nID        : #' + data.withdrawal_id + '\nCurrency  : ' + data.currency + '\nNetwork   : ' + (data.network || '').toUpperCase() + '\nTo        : ' + address + '\nInput     : ' + formatFiat(rawAmount, selectedFiat, 2) + '\nAmount    : $' + data.amount_usd + '\nFee       : $' + data.fee_usd + '\nDeducted  : $' + data.total_deducted + '\n\nRequest saved and queued for further processing.';
                            }
                            window.loadCryptoHistory();
                        } else if (terminal) {
                            terminal.style.color = 'var(--red)';
                            terminal.textContent = '✗ ' + (data.message || JSON.stringify(data));
                        }
                    }
                } catch (error) {
                    if (terminal) {
                        terminal.style.color = 'var(--red)';
                        terminal.textContent = '✗ Request failed. ' + (error && error.message ? error.message : 'Unexpected error');
                    }
                }
                if (submitBtn) submitBtn.disabled = false;
            };

            if (fiatToggle) {
                fiatToggle.querySelectorAll('.crypto-fiat-btn').forEach(btn => {
                    btn.addEventListener('click', function () {
                        const nextFiat = btn.dataset.fiat;
                        if (nextFiat === selectedFiat) return;
                        const amountInput = document.getElementById('crypto-amount');
                        const currentAmount = parseFloat((amountInput || {}).value) || 0;
                        const currentUsdAmount = convertInputToUsd(currentAmount);
                        selectedFiat = nextFiat;
                        if (amountInput) {
                            amountInput.value = selectedFiat === 'INR'
                                ? Math.round(currentUsdAmount * INR_PER_USD)
                                : currentUsdAmount.toFixed(2).replace(/\.00$/, '');
                        }
                        syncFiatUi();
                        updateBalanceDisplay();
                        window.loadCryptoHistory();
                        window.updateCryptoPreview();
                    });
                });
            }

            renderCoins();
            syncFiatUi();
            loadWalletBalance();
            loadCoins();
            window.updateCryptoPreview();
            window.loadCryptoHistory();
        }

        if (module === 'position-list') {
            loadWorkspaceData();
        }
    })();
