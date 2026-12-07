import React, { useEffect, useMemo, useRef, useState } from 'react'

const api = async (url, options = {}) => {
  const response = await fetch(url, options)
  const data = await response.json().catch(() => ({ detail: response.statusText }))
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`)
  return data
}

const percent = value => `${Math.round((Number(value) || 0) * 100)}%`
const seconds = milliseconds => `${(Number(milliseconds || 0) / 1000).toFixed(2)} sec`
const dollars = value => `$${(Number(value) || 0).toFixed(4)}`
const niceWords = value => String(value || 'Not available').replaceAll('_', ' ').replace(/\b\w/g, letter => letter.toUpperCase())

const PAGE_TITLES = {
  chat: 'Customer chat',
  guide: 'How NeuroRoute works',
  orders: 'Orders',
  knowledge: 'Store information',
  tickets: 'Support tickets',
  analytics: 'Performance'
}

const stepNames = {
  small_llm: 'Small model answers the question',
  large_llm: 'Large model handles the harder question',
  response_generation: 'Write the customer reply',
  vision_analysis: 'Look at the product photo',
  document_extraction: 'Read the uploaded file',
  audio_transcription: 'Turn the audio into text',
  order_lookup: 'Check the order record',
  knowledge_retrieval: 'Find the right store information',
  answer_verification: 'Check the answer against the facts',
  human_approval: 'Ask a staff member to review',
  ticket_creation: 'Create a support ticket',
  confidence_check: 'Check how well the answer is supported',
  escalation: 'Try the Large model again',
  termination: 'Stop after the checks are complete'
}

const stepDescriptions = {
  small_llm: 'A quick model is enough for this question.',
  large_llm: 'A stronger model is used for a harder question or a second try.',
  response_generation: 'The AI prepares a reply using the information it found.',
  vision_analysis: 'The photo is checked for visible product details or damage.',
  document_extraction: 'Text and useful details are read from the file.',
  audio_transcription: 'The spoken message is changed into written words.',
  order_lookup: 'The saved order details are checked instead of guessed.',
  knowledge_retrieval: 'The app searches the store rules and uploaded files.',
  answer_verification: 'Important statements are checked against the information found.',
  human_approval: 'A staff member must decide before the next business step.',
  ticket_creation: 'The customer problem is saved so staff can follow it up.',
  confidence_check: 'The app checks how much proof supports the reply.',
  escalation: 'The first answer needs more support, so a stronger model gets one try.',
  termination: 'The system stops instead of repeating model calls without a limit.'
}

function App() {
  const [tab, setTab] = useState('chat')
  const [messages, setMessages] = useState([{
    role: 'assistant',
    content: 'Hi Divyansh! I can help with orders, delivery, returns, replacements and store rules. Try “Where is my order NR-1002?” or upload an invoice or product photo.'
  }])
  const [text, setText] = useState('')
  const [files, setFiles] = useState([])
  const [busy, setBusy] = useState(false)
  const [conversationId, setConversationId] = useState(null)
  const [inspect, setInspect] = useState(null)
  const [toast, setToast] = useState('')
  const [loadError, setLoadError] = useState('')
  const [metrics, setMetrics] = useState(null)
  const [tickets, setTickets] = useState([])
  const [orders, setOrders] = useState([])
  const [knowledge, setKnowledge] = useState([])
  const [modelStatus, setModelStatus] = useState(null)
  const [feedbackState, setFeedbackState] = useState({})
  const chatFileRef = useRef(null)
  const knowledgeFileRef = useRef(null)
  const chatEnd = useRef(null)

  const notify = message => {
    setToast(message)
    window.setTimeout(() => setToast(''), 3600)
  }

  const refresh = async (quiet = false) => {
    try {
      const [m, t, k, s, o] = await Promise.all([
        api('/api/metrics'), api('/api/tickets'), api('/api/admin/knowledge'), api('/api/models'), api('/api/orders')
      ])
      setMetrics(m)
      setTickets(t)
      setKnowledge(k)
      setModelStatus(s)
      setOrders(o)
      setLoadError('')
      if (!quiet) notify('The latest information is loaded.')
    } catch (error) {
      setLoadError(error.message)
      if (!quiet) notify(`Could not refresh: ${error.message}`)
    }
  }

  useEffect(() => { refresh(true) }, [])
  useEffect(() => { chatEnd.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])

  const send = async () => {
    if ((!text.trim() && !files.length) || busy) return
    setBusy(true)
    const userText = text.trim() || 'Please check the file I attached and help me.'
    const pickedFiles = [...files]
    setMessages(previous => [...previous, { role: 'user', content: userText, attachments: pickedFiles.map(file => file.name) }])
    setText('')

    try {
      const fileIds = []
      for (const file of pickedFiles) {
        const form = new FormData()
        form.append('file', file)
        form.append('customer_id', 'cust_001')
        const uploaded = await api('/api/upload', { method: 'POST', body: form })
        fileIds.push(uploaded.id)
      }
      const result = await api('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: userText, customer_id: 'cust_001', conversation_id: conversationId, file_ids: fileIds })
      })
      setFiles([])
      setConversationId(result.conversation_id)
      setMessages(previous => [...previous, { role: 'assistant', content: result.answer, meta: result }])
      setInspect(result)
      await refresh(true)
    } catch (error) {
      setMessages(previous => [...previous, { role: 'assistant', content: `I could not finish that request. ${error.message}` }])
      notify(error.message)
    } finally {
      setBusy(false)
    }
  }

  const startNewChat = () => {
    setMessages([{ role: 'assistant', content: 'New chat started. Ask about an order, store rule, invoice or product problem.' }])
    setConversationId(null)
    setInspect(null)
    setFiles([])
    setText('')
    notify('A new chat is ready.')
  }

  const uploadKnowledge = async event => {
    const selected = Array.from(event.target.files || [])
    if (!selected.length) return
    setBusy(true)
    let added = 0
    for (const file of selected) {
      const form = new FormData()
      form.append('file', file)
      try {
        await api('/api/admin/knowledge', { method: 'POST', body: form })
        added += 1
      } catch (error) {
        notify(`${file.name}: ${error.message}`)
      }
    }
    event.target.value = ''
    await refresh(true)
    setBusy(false)
    if (added) notify(`${added} file${added === 1 ? '' : 's'} added to store information.`)
  }

  const decideTicket = async (id, decision) => {
    try {
      await api(`/api/tickets/${id}/decision?decision=${decision}`, { method: 'POST' })
      await refresh(true)
      notify(decision === 'approve' ? 'Ticket approved. The next step can now be arranged by the store team.' : 'Ticket marked as not approved.')
    } catch (error) { notify(error.message) }
  }

  const runBenchmark = async () => {
    setBusy(true)
    try {
      const result = await api('/api/benchmark/run', { method: 'POST' })
      setInspect({ benchmark: result })
      setTab('analytics')
      await refresh(true)
      notify('The comparison has finished.')
    } catch (error) { notify(`Comparison could not run: ${error.message}`) }
    finally { setBusy(false) }
  }

  const sendFeedback = async (runId, resolved) => {
    if (!runId) { notify('This reply does not have a saved run to rate.'); return }
    try {
      await api(`/api/runs/${runId}/feedback?resolved=${resolved}`, { method: 'POST' })
      setFeedbackState(previous => ({ ...previous, [runId]: resolved }))
      notify(resolved ? 'Thanks. We marked this answer as helpful.' : 'Thanks. We marked this answer as not helpful. The router can use this feedback for future choices.')
      await refresh(true)
    } catch (error) { notify(error.message) }
  }

  const deleteKnowledge = async id => {
    try {
      await api(`/api/admin/knowledge/${id}`, { method: 'DELETE' })
      await refresh(true)
      notify('The file was removed from store information.')
    } catch (error) { notify(error.message) }
  }

  const chooseExample = example => {
    setTab('chat')
    setText(example)
    notify('Example added to the message box. Press Send when ready.')
  }

  const installedModels = modelStatus?.ollama?.models || []
  const isInstalled = configuredName => Boolean(configuredName && installedModels.some(name => name === configuredName || name.startsWith(`${configuredName}:`)))
  const modelAvailability = {
    small: isInstalled(modelStatus?.configured?.small),
    large: isInstalled(modelStatus?.configured?.large),
    vision: isInstalled(modelStatus?.configured?.vision)
  }
  const modelReady = Boolean(modelStatus?.ollama?.available && modelAvailability.small && modelAvailability.large)
  const runtimeText = !modelStatus
    ? 'Checking AI setup…'
    : !modelStatus.ollama?.available
      ? 'Demo answers · AI models are not running'
      : modelReady ? 'Small and Large models are ready' : 'Some AI models need setup'
  const runtimeState = modelReady ? 'ready' : modelStatus?.ollama?.available ? 'setup' : 'demo'
  const pendingTickets = useMemo(() => tickets.filter(ticket => ticket.status === 'pending_approval').length, [tickets])

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">N</div>
          <div className="brand-copy"><b>NeuroRoute</b><small>Customer help, made smarter</small></div>
        </div>
        <div className="store-chip"><span className="online-dot" /> Demo Store</div>
        <nav className="main-nav" aria-label="Main menu">
          {[
            ['chat', '💬', 'Customer chat'], ['guide', '🧭', 'How it works'], ['orders', '📦', 'Orders'],
            ['knowledge', '📚', 'Store information'], ['tickets', '🎫', `Support tickets${pendingTickets ? ` (${pendingTickets})` : ''}`],
            ['analytics', '📊', 'Performance']
          ].map(([id, icon, label]) => (
            <button type="button" key={id} className={`nav-item ${tab === id ? 'active' : ''}`} onClick={() => setTab(id)}>
              <span className="nav-icon">{icon}</span><span>{label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className={`runtime-card ${runtimeState}`}>
            <div className="runtime-card-title">{runtimeText}</div>
            <p>{modelReady ? 'Real local AI answers are available. The Vision model is used when it is installed and a photo needs checking.' : modelStatus?.ollama?.available ? 'The AI service is running, but one or more models are missing. The website can still use demo replies.' : 'The website still works with demo replies. Start Ollama and download the models to use local AI.'}</p>
          </div>
          <div className="profile-row"><div className="avatar">DD</div><div><b>Divyansh Demo</b><small>Demo customer</small></div></div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-title">
            <div className="eyebrow">CUSTOMER SUPPORT AND ORDER HELP</div>
            <h1>NeuroRoute: Self-Optimizing AI Inference Architecture</h1>
            <p>{PAGE_TITLES[tab]}</p>
          </div>
          <div className="top-actions">
            <span className={`connection-pill ${runtimeState === 'ready' ? 'connected' : runtimeState === 'setup' ? 'setup' : 'offline'}`}><span />{runtimeText}</span>
            <button type="button" className="button button-light refresh-button" onClick={() => refresh(false)}>↻ Refresh</button>
          </div>
        </header>

        {loadError && <div className="page-alert warning"><b>Could not load all information.</b><span>{loadError}</span><button type="button" onClick={() => refresh(false)}>Try again</button></div>}

        {tab === 'chat' && (
          <div className="chat-layout">
            <section className="chat-card">
              <div className="chat-card-head">
                <div className="bot-avatar">✦</div>
                <div><b>NeuroBot</b><small>Ask a question or upload a file</small></div>
                <button type="button" className="button button-light new-chat-button" onClick={startNewChat}>＋ New chat</button>
              </div>
              <div className="messages-area">
                {messages.map((message, index) => (
                  <div key={index} className={`message-row ${message.role}`}>
                    <div className="message-avatar">{message.role === 'assistant' ? '✦' : 'DD'}</div>
                    <div className="message-body">
                      <div className="message-name">{message.role === 'assistant' ? 'NeuroBot' : 'Divyansh'}</div>
                      <div className="message-bubble">{message.content}
                        {message.attachments?.length > 0 && <div className="attachment-list">{message.attachments.map(name => <span key={name}>📎 {name}</span>)}</div>}
                      </div>
                      {message.meta && (
                        <>
                          <button type="button" className="text-button" onClick={() => setInspect(message.meta)}>See how this answer was made ↓</button>
                          <div className="feedback-row">
                            <span>Did this solve your problem?</span>
                            <button type="button" onClick={() => sendFeedback(message.meta.run_id, true)} disabled={feedbackState[message.meta.run_id] !== undefined}>Yes</button>
                            <button type="button" onClick={() => sendFeedback(message.meta.run_id, false)} disabled={feedbackState[message.meta.run_id] !== undefined}>No</button>
                            {feedbackState[message.meta.run_id] !== undefined && <b>{feedbackState[message.meta.run_id] ? 'Helpful' : 'Not helpful'}</b>}
                          </div>
                        </>
                      )}
                    </div>
                  </div>
                ))}
                {busy && <div className="message-row assistant"><div className="message-avatar">✦</div><div className="message-body"><div className="message-name">NeuroBot</div><div className="message-bubble typing">Checking what is needed and preparing an answer…</div></div></div>}
                <div ref={chatEnd} />
              </div>
              <div className="example-row">
                <span>Try:</span>
                <button type="button" onClick={() => setText('What is your return policy?')}>Return rules</button>
                <button type="button" onClick={() => setText('Where is my order NR-1002?')}>Track an order</button>
                <button type="button" onClick={() => setText('My laptop arrived damaged. I want a replacement for order NR-1001.')}>Damaged product</button>
              </div>
              {files.length > 0 && <div className="selected-files">{files.map((file, index) => <span className="selected-file" key={`${file.name}-${index}`}>📎 {file.name}<button type="button" aria-label={`Remove ${file.name}`} onClick={() => setFiles(current => current.filter((_, i) => i !== index))}>×</button></span>)}</div>}
              <div className="message-composer">
                <button type="button" className="button button-light attach-button" onClick={() => chatFileRef.current?.click()}>＋ Add file</button>
                <input ref={chatFileRef} type="file" hidden multiple accept=".pdf,.docx,.txt,.csv,.png,.jpg,.jpeg,.webp,.wav,.mp3,.m4a,.ogg,.webm" onChange={event => { setFiles(current => [...current, ...Array.from(event.target.files || [])]); event.target.value = '' }} />
                <input className="message-input" value={text} onChange={event => setText(event.target.value)} onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); send() } }} placeholder="Write your question here…" aria-label="Your question" />
                <button type="button" className="button button-primary send-button" disabled={busy || (!text.trim() && !files.length)} onClick={send}>{busy ? 'Working…' : 'Send message ↑'}</button>
              </div>
              <p className="privacy-note">Demo account: Divyansh Demo · Use sample information only. Audio reading needs the optional speech package.</p>
            </section>

            <aside className="side-card answer-guide-card">
              <div className="section-heading"><div><span className="section-icon purple">🪄</span><h2>What NeuroRoute did</h2></div><span className="live-label">LIVE</span></div>
              {inspect && !inspect.benchmark ? <ExecutionSummary result={inspect} modelStatus={modelStatus} /> : (
                <div className="empty-side-state"><div className="empty-illustration">🧠</div><h3>Your answer steps will appear here</h3><p>Send a message to see which model and tools NeuroRoute chose, how it checked the answer and how long it took.</p><button type="button" className="button button-light" onClick={() => setTab('guide')}>See how it works</button></div>
              )}
            </aside>
          </div>
        )}

        {tab === 'guide' && <HowItWorks onTry={chooseExample} runtimeText={runtimeText} runtimeReady={modelReady} />}

        {tab === 'orders' && (
          <div className="page-content">
            <PageIntro title="Your demo orders" text="These sample orders help NeuroRoute answer tracking and replacement questions." action={<button type="button" className="button button-light" onClick={() => refresh(false)}>↻ Refresh orders</button>} />
            <div className="data-card">
              {orders.length ? <div className="table-wrap"><table><thead><tr><th>Order</th><th>Product</th><th>Status</th><th>Order date</th><th>Delivery date</th><th>Amount</th><th>Tracking number</th></tr></thead><tbody>{orders.map(order => <tr key={order.id}><td><b>{order.id}</b></td><td>{order.product}</td><td><span className={`status-badge ${order.status}`}>{niceWords(order.status)}</span></td><td>{order.order_date}</td><td>{order.delivery_date || 'Not set'}</td><td>${Number(order.amount).toFixed(2)}</td><td>{order.tracking_code || 'Not available'}</td></tr>)}</tbody></table></div> : <EmptyState title="No orders found" text="Refresh the page or check that the backend is running." />}
            </div>
            <InfoBox title="How order checks work" text="When a customer asks about an order, NeuroRoute looks up that order in the store database. It does not guess delivery dates or tracking numbers." />
          </div>
        )}

        {tab === 'knowledge' && (
          <div className="page-content">
            <PageIntro title="Store information" text="Add return rules, delivery details, warranty files and FAQs. NeuroRoute can search these files before answering customers." action={<button type="button" className="button button-primary" onClick={() => knowledgeFileRef.current?.click()}>＋ Add store files</button>} />
            <input ref={knowledgeFileRef} type="file" hidden multiple accept=".pdf,.docx,.txt,.csv" onChange={uploadKnowledge} />
            <InfoBox title="What happens after upload?" text="The app reads the text in each file and saves it in the store's local knowledge area. When a customer asks a related question, NeuroRoute searches the saved text and uses matching parts as evidence." />
            <div className="data-card">
              <div className="data-card-heading"><div><h2>Saved files</h2><p>{knowledge.length} file(s) available to help answer questions</p></div></div>
              {knowledge.length === 0 ? <EmptyState title="No extra files yet" text="The demo store already has sample delivery, return and warranty information. Add your own PDF, Word, text or CSV file here." /> : knowledge.map(file => (
                <div className="file-item" key={file.id}><div className="file-symbol">📄</div><div className="file-item-info"><b>{file.filename}</b><small>{Number(file.extracted_characters || 0).toLocaleString()} characters read · Added {new Date(file.created_at).toLocaleDateString()}</small></div><span className="status-badge good">Ready to search</span><button type="button" className="button button-danger-light" onClick={() => deleteKnowledge(file.id)}>Remove</button></div>
              ))}
            </div>
            <div className="data-card"><h2>File types you can add</h2><div className="file-type-list"><span>PDF</span><span>Word (DOCX)</span><span>Text (TXT)</span><span>Spreadsheet (CSV)</span></div></div>
          </div>
        )}

        {tab === 'tickets' && (
          <div className="page-content">
            <PageIntro title="Support tickets" text="A ticket is a saved record of a customer problem that needs a person or a later step to finish it." action={<button type="button" className="button button-light" onClick={() => refresh(false)}>↻ Refresh tickets</button>} />
            <TicketGuide />
            <div className="data-card">
              <div className="data-card-heading"><div><h2>Customer requests</h2><p>{pendingTickets} waiting for a staff decision · {tickets.length} total</p></div></div>
              {tickets.length === 0 ? <EmptyState title="No support tickets yet" text="Go to Customer chat and try: My laptop arrived damaged. I want a replacement for order NR-1001." action={<button type="button" className="button button-primary" onClick={() => chooseExample('My laptop arrived damaged. I want a replacement for order NR-1001.')}>Try the damaged-product example</button>} /> : (
                <div className="ticket-list">{tickets.map(ticket => (
                  <div className="ticket-item" key={ticket.id}>
                    <div className="ticket-symbol">🎫</div>
                    <div className="ticket-main"><div className="ticket-title-row"><b>{ticket.id}</b><span className={`status-badge ${ticket.status === 'pending_approval' ? 'waiting' : ticket.status === 'rejected' ? 'bad' : 'good'}`}>{ticketStatus(ticket.status)}</span></div><p>{ticket.description}</p><small>Customer: Divyansh Demo {ticket.order_id ? `· Order: ${ticket.order_id}` : ''} · {new Date(ticket.created_at).toLocaleString()}</small>
                      {ticket.status === 'pending_approval' ? <div className="ticket-action-area"><span>This request is waiting for a staff decision.</span><div><button type="button" className="button button-approve" onClick={() => decideTicket(ticket.id, 'approve')}>Approve request</button><button type="button" className="button button-danger-light" onClick={() => decideTicket(ticket.id, 'reject')}>Do not approve</button></div></div> : <div className="ticket-outcome">{ticket.status === 'rejected' ? 'This request was not approved.' : 'This request was approved for the next step. No parcel or refund is sent by this demo.'}</div>}
                    </div>
                  </div>
                ))}</div>
              )}
            </div>
          </div>
        )}

        {tab === 'analytics' && (
          <div className="page-content">
            <PageIntro title="How well is NeuroRoute working?" text="See how many requests were handled, which models were used, how long answers took and how adaptive routing compares with one fixed route." action={<button type="button" className="button button-primary" disabled={busy} onClick={runBenchmark}>{busy ? 'Running…' : '▶ Compare both systems'}</button>} />
            <div className="stats-grid">
              <StatCard label="Questions handled" value={metrics?.total_runs ?? 0} colour="purple" />
              <StatCard label="Average answer time" value={seconds(metrics?.avg_latency_ms)} detail="Seconds" colour="blue" />
              <StatCard label="Average tokens used" value={Math.round(metrics?.avg_tokens ?? 0)} colour="orange" />
              <StatCard label="AI service cost" value={dollars(metrics?.api_cost_usd)} detail="No paid API used in local mode" colour="purple" />
              <StatCard label="Times a stronger model was used" value={metrics?.escalations ?? 0} colour="green" />
            </div>
            <div className="compare-grid"><CompareCard title="NeuroRoute chooses the route" data={metrics?.adaptive} /><CompareCard title="One fixed route for every question" data={metrics?.fixed} /></div>
            <div className="data-card"><div className="data-card-heading"><div><h2>Recent questions</h2><p>Each row is one request handled by the system.</p></div></div>
              {metrics?.recent_runs?.length ? <div className="table-wrap"><table><thead><tr><th>Question type</th><th>System</th><th>Answer time</th><th>Tokens</th><th>Evidence score</th><th>Used stronger model?</th></tr></thead><tbody>{metrics.recent_runs.map(run => <tr key={run.id}><td>{niceWords(run.intent)}</td><td>{run.mode === 'fixed' ? 'Fixed route' : 'NeuroRoute'}</td><td>{seconds(run.latency_ms)}</td><td>{run.tokens}</td><td>{percent(run.confidence)}</td><td>{run.escalated ? 'Yes' : 'No'}</td></tr>)}</tbody></table></div> : <EmptyState title="No questions recorded yet" text="Send a few messages in Customer chat to see real results here." />}
            </div>
            <div className="data-card"><div className="data-card-heading"><div><h2>AI parts available</h2><p>We use simple names here so it is clear what each part does.</p></div><span className={`status-badge ${modelReady ? 'good' : 'waiting'}`}>{runtimeText}</span></div>
              <div className="model-tiles"><ModelTile name="Small model" detail="Quick questions and simple replies" icon="⚡" ready={modelAvailability.small} /><ModelTile name="Large model" detail="Harder questions and second attempts" icon="🧠" ready={modelAvailability.large} /><ModelTile name="Vision model" detail="Looks at product photos" icon="👁️" ready={modelAvailability.vision} /><ModelTile name="Store search" detail="Finds answers in uploaded files and policies" icon="📚" ready /></div>
            </div>
            {inspect?.benchmark && <Benchmark result={inspect.benchmark} />}
            <InfoBox title="How to read the numbers" text="Answer time is shown in seconds. Tokens show roughly how much text the AI processed and produced. AI service cost is the amount paid to a model provider. It is $0.00 in this local demo because models run on your computer; your computer still uses memory, processor power and electricity." />
          </div>
        )}
        {toast && <div className="toast" role="status">{toast}</div>}
      </main>
    </div>
  )
}

function ticketStatus(status) {
  if (status === 'pending_approval') return 'Waiting for staff'
  if (status === 'approved_for_processing') return 'Approved for next step'
  if (status === 'rejected') return 'Not approved'
  return niceWords(status)
}

function PageIntro({ title, text, action }) {
  return <div className="page-intro"><div><h2>{title}</h2><p>{text}</p></div>{action}</div>
}

function InfoBox({ title, text }) {
  return <div className="info-box"><span className="info-icon">💡</span><div><b>{title}</b><p>{text}</p></div></div>
}

function EmptyState({ title, text, action }) {
  return <div className="empty-state"><div>🌱</div><h3>{title}</h3><p>{text}</p>{action}</div>
}

function StatCard({ label, value, detail, colour }) {
  return <div className={`stat-card ${colour}`}><small>{label}</small><strong>{value}</strong>{detail && <span>{detail}</span>}</div>
}

function ModelTile({ name, detail, icon, ready }) {
  return <div className="model-tile"><span>{icon}</span><div><b>{name}</b><small>{detail}</small><em className={ready ? 'model-ready' : 'model-missing'}>{ready ? 'Ready' : 'Not installed'}</em></div></div>
}

function CompareCard({ title, data }) {
  return <div className="compare-card"><h3>{title}</h3><div className="compare-values"><div><small>Questions</small><strong>{data?.count ?? 0}</strong></div><div><small>Average time</small><strong>{seconds(data?.avg_latency_ms)}</strong></div><div><small>Average tokens</small><strong>{Math.round(data?.avg_tokens ?? 0)}</strong></div><div><small>AI service cost</small><strong>{dollars(data?.avg_api_cost_usd)}</strong></div><div><small>Evidence score</small><strong>{percent(data?.avg_confidence)}</strong></div></div></div>
}

function ExecutionSummary({ result }) {
  const route = result.route || {}
  const modelCalls = route.model_calls || []
  const plannedSteps = route.steps || []
  const executedSteps = route.executed_steps || []
  const stepsToShow = executedSteps.length ? executedSteps : plannedSteps
  const verification = result.verification || {}
  const friendlyLevel = route.complexity === 'low' ? 'Simple request' : route.complexity === 'high' ? 'Needs several steps' : 'Needs a few steps'
  const modelName = call => {
    if (call.component === 'vision_model') return 'Vision model'
    if (String(call.component).toLowerCase().includes('verifier')) return 'Answer checker'
    if (call.component === 'escalation_model') return 'Large model'
    if (call.component === 'response_model') return route.complexity === 'high' ? 'Large model' : 'Small model'
    return route.complexity === 'high' ? 'Large model' : 'Small model'
  }
  const stepState = status => {
    if (['completed', 'success', 'created'].includes(status)) return 'Done'
    if (status === 'unavailable') return 'Not available'
    if (status === 'skipped') return 'Not needed'
    return niceWords(status || 'Planned')
  }
  return <div className="execution-summary">
    <div className="detected-card"><small>What kind of question?</small><b>{niceWords(result.intent)}</b><span>{friendlyLevel}</span></div>
    <div className="execution-block"><h3>What NeuroRoute did</h3>
      {stepsToShow.map((step, index) => <div className="simple-step" key={`${step.node}-${index}`}><span>{index + 1}</span><div><b>{stepNames[step.node] || niceWords(step.node)}</b><small>{stepDescriptions[step.node] || 'This part helps complete the customer request.'}</small></div><em className={`step-state ${stepState(step.status) === 'Done' ? 'done' : ''}`}>{stepState(step.status)}</em></div>)}
      {!stepsToShow.length && <p className="small-help">No step list was returned for this request.</p>}
    </div>
    <div className="execution-block"><h3>Models used</h3>
      {modelCalls.length ? modelCalls.map((call, index) => <div className="used-model" key={`${call.component}-${index}`}><span className="model-dot">{call.component === 'vision_model' ? '👁️' : '🤖'}</span><div><b>{modelName(call)}</b><small>{Number(call.tokens || 0)} tokens · {seconds(call.latency_ms)}</small></div><span className={`status-badge ${call.status === 'success' ? 'good' : 'waiting'}`}>{call.status === 'success' ? 'Used' : call.status === 'fallback' ? 'Demo reply' : 'Not available'}</span></div>) : <p className="small-help">No live model was used. The app used its built-in demo reply.</p>}
    </div>
    <div className="confidence-card"><div className="confidence-top"><div><h3>How well was the answer supported?</h3><small>This is an evidence score, not a promise that the answer is always correct. {verification.verifier === 'ollama' ? 'The AI answer checker was used.' : verification.verifier === 'deterministic_fallback' ? 'A basic evidence check was used because the AI checker was unavailable.' : 'No separate answer checker was needed.'}</small></div><strong>{percent(verification.score ?? result.confidence)}</strong></div>
      <div className="score-track"><span style={{ width: `${Math.max(0, Math.min(100, Number(verification.score ?? result.confidence) * 100))}%` }} /></div>
      {(verification.claims || []).length ? <div className="claim-list">{verification.claims.slice(0, 4).map((claim, index) => <div className="claim-row" key={index}><b className={`claim-state ${claim.status}`}>{claim.status === 'supported' ? 'Supported' : claim.status === 'contradicted' ? 'Does not match' : 'Not confirmed'}</b><span>{claim.claim}</span></div>)}</div> : <p className="small-help">No separate claim list was returned. Check the answer against the store information shown above.</p>}
    </div>
    <div className="mini-result-grid"><div><small>Time taken</small><b>{seconds(result.metrics?.latency_ms)}</b></div><div><small>Tokens used</small><b>{result.metrics?.total_tokens ?? 0}</b></div><div><small>AI service cost</small><b>{dollars(result.metrics?.api_cost_usd)}</b></div><div><small>Used stronger model?</small><b>{result.escalated ? 'Yes' : 'No'}</b></div></div>
    {result.escalated && <div className="notice-success">The first answer needed more checking, so NeuroRoute tried the Large model.</div>}
    {result.human_handoff && <div className="notice-warning">A staff member needs to review this request{result.ticket?.id ? ` · Ticket ${result.ticket.id}` : ''}.</div>}
    {result.ticket && <div className="ticket-created-note">🎫 Support ticket created: <b>{result.ticket.id}</b>. Open Support tickets to review it.</div>}
    {route.learning_policy?.adjustment === 'promoted_to_large_model' && <div className="notice-info">Past customer feedback caused NeuroRoute to choose the Large model for this type of question.</div>}
  </div>
}

function HowItWorks({ onTry, runtimeText, runtimeReady }) {
  return <div className="page-content guide-page">
    <PageIntro title="How NeuroRoute works" text="This page explains what happens in simple words, from the moment a customer asks a question until the answer is checked." action={<span className={`status-badge ${runtimeReady ? 'good' : 'waiting'}`}>{runtimeText}</span>} />
    <section className="guide-hero"><div><span className="guide-kicker">IN SIMPLE WORDS</span><h2>One question. The right tools. A checked answer.</h2><p>NeuroRoute does not use the same large model for every question. It first works out what help is needed, then chooses only the parts that are useful.</p></div><div className="guide-hero-art">🧠<span>→</span>💬</div></section>
    <div className="guide-section"><div className="guide-section-title"><span>✓</span><div><h2>What each page is for</h2><p>Use this as a simple tour of the whole website.</p></div></div>
      <div className="page-guide-grid">
        <div className="page-guide-card page-chat"><span>💬</span><h3>Customer chat</h3><p>Ask a question, attach an invoice or product photo, and see which help NeuroRoute chose.</p></div>
        <div className="page-guide-card page-orders"><span>📦</span><h3>Orders</h3><p>See the sample orders. Ask about an order number and the app checks the saved order record.</p></div>
        <div className="page-guide-card page-store"><span>📚</span><h3>Store information</h3><p>Add return rules, delivery details and warranty files. NeuroRoute searches these files when customers ask questions.</p></div>
        <div className="page-guide-card page-tickets"><span>🎫</span><h3>Support tickets</h3><p>See customer problems that need staff review. Approve or decline a request and its status is saved.</p></div>
        <div className="page-guide-card page-performance"><span>📊</span><h3>Performance</h3><p>See answer time in seconds, tokens used, which models ran and a comparison with one fixed route.</p></div>
      </div>
      <div className="page-guide-note"><b>What can customers upload?</b><p>PDF, Word documents, text files, CSV spreadsheets and product pictures. Audio files can be used when the optional speech package is installed.</p></div>
    </div>
    <div className="guide-section"><div className="guide-section-title"><span>1</span><div><h2>What happens when a customer sends a message?</h2><p>These steps happen automatically. The customer does not choose the model.</p></div></div>
      <div className="guide-steps">
        <GuideStep number="1" title="Understand the question" text="NeuroRoute checks the words and any files. It works out whether the customer needs a quick answer, an order check, a document check or a more careful review." color="blue" icon="🔎" />
        <GuideStep number="2" title="Choose the right help" text="It chooses a Small model, Large model, Vision model, store search or a business tool. It can combine several of them when the question needs more work." color="purple" icon="🧩" />
        <GuideStep number="3" title="Do the work" text="The chosen parts read the file, look at a photo, search store rules, check an order or write a reply." color="orange" icon="⚙️" />
        <GuideStep number="4" title="Check the answer" text="A separate check compares important statements with store files and real results from the order or ticket tools." color="green" icon="🛡️" />
        <GuideStep number="5" title="Finish or ask for more help" text="If the answer is well supported, it is sent to the customer. If not, NeuroRoute can try the Large model or ask a staff member to review the issue." color="pink" icon="✅" />
      </div>
    </div>
    <div className="guide-section"><div className="guide-section-title"><span>2</span><div><h2>Meet the models</h2><p>These are the simple names used throughout this website.</p></div></div>
      <div className="model-explain-grid">
        <div className="model-explain small-model"><div>⚡</div><h3>Small model</h3><p>Fast and light. It handles greetings, simple questions and short replies.</p><b>Example: “What time do you open?”</b></div>
        <div className="model-explain large-model"><div>🧠</div><h3>Large model</h3><p>More capable. It is used for harder questions or when the first answer needs another try.</p><b>Example: Comparing two warranty files.</b></div>
        <div className="model-explain vision-model"><div>👁️</div><h3>Vision model</h3><p>Looks at a photo and describes what it can see, such as visible damage to a product.</p><b>Example: A photo of a cracked laptop screen.</b></div>
      </div>
    </div>
    <div className="guide-section"><div className="guide-section-title"><span>3</span><div><h2>How the answer check works</h2><p>NeuroRoute checks facts instead of trusting an answer just because it sounds certain.</p></div></div>
      <div className="confidence-explainer">
        <div className="confidence-intro"><div className="big-shield">🛡️</div><div><h3>The answer checker looks for proof</h3><p>It checks the answer against store rules, uploaded files, order records and completed actions.</p></div></div>
        <div className="evidence-grid">
          <div><span className="evidence-mark supported">✓</span><b>Supported</b><p>The store information or tool result backs up this statement.</p></div>
          <div><span className="evidence-mark unknown">?</span><b>Not confirmed</b><p>The system could not find enough proof. It should not guess.</p></div>
          <div><span className="evidence-mark contradicted">×</span><b>Does not match</b><p>The statement conflicts with the store information or tool result.</p></div>
        </div>
        <div className="confidence-note"><b>What does the percentage mean?</b><p>It is an evidence score, not the chance that the answer is correct. In the AI check, a supported statement adds 1 point, an unconfirmed statement adds 0.25, and a statement that conflicts adds 0. If there is no trusted source, the score is limited to 35%. When the AI checker is not available, the app uses a simpler check based on saved records and found documents. That simpler check cannot prove every sentence.</p></div>
      </div>
    </div>
    <div className="guide-section"><div className="guide-section-title"><span>4</span><div><h2>When does NeuroRoute ask for more help?</h2><p>It has limits so it does not keep using models forever.</p></div></div>
      <div className="plain-cards two-col"><div className="plain-card"><h3>Try a stronger model</h3><p>When local models are running, a low evidence score or a serious mismatch can trigger one retry with the Large model. The system has a maximum number of steps, so it cannot keep trying forever.</p></div><div className="plain-card"><h3>Ask a staff member</h3><p>Refunds, replacements and serious or unclear cases can create a support ticket. A person reviews the request before the next business step. The AI does not send a parcel or issue a refund.</p></div></div>
    </div>
    <div className="guide-section"><div className="guide-section-title"><span>5</span><div><h2>How support tickets work</h2><p>A ticket is a saved record of a problem that needs a person or a later action.</p></div></div><TicketGuide /></div>
    <div className="guide-section"><div className="guide-section-title"><span>6</span><div><h2>How we measure the work</h2><p>Open Performance to see the actual results recorded by the app.</p></div></div>
      <div className="guide-measure-grid"><div><b>Time</b><p>How many seconds the request took.</p></div><div><b>Tokens</b><p>How much text the models processed and produced.</p></div><div><b>Models used</b><p>Which model names were needed for the request.</p></div><div><b>Comparison</b><p>NeuroRoute against one fixed route using the same example questions.</p></div></div>
      <div className="feedback-learning-note"><b>How NeuroRoute learns from feedback</b><p>After a customer marks an answer as helpful or not helpful, the result is saved. If one low-risk question type gets at least five votes and fewer than 80% are marked helpful, future questions of that type are moved to the Large model. Risky questions are never moved down to a smaller model.</p></div>
    </div>
    <div className="guide-try"><div><h2>Try it yourself</h2><p>Load an example into the chat. You can read it or change it before sending.</p></div><div className="guide-try-buttons"><button type="button" className="button button-light" onClick={() => onTry('What is your return policy?')}>Try a simple policy question</button><button type="button" className="button button-primary" onClick={() => onTry('My laptop arrived damaged. I want a replacement for order NR-1001.')}>Try a damaged-product request</button></div></div>
  </div>
}

function GuideStep({ number, title, text, color, icon }) {
  return <div className={`guide-step ${color}`}><span className="guide-step-number">{number}</span><span className="guide-step-icon">{icon}</span><div><h3>{title}</h3><p>{text}</p></div></div>
}

function TicketGuide() {
  return <div className="ticket-guide">
    <div className="ticket-guide-step"><span>1</span><div><b>Customer asks for help</b><p>For example, the customer says a product arrived damaged and asks for a replacement.</p></div></div>
    <div className="ticket-guide-step"><span>2</span><div><b>NeuroRoute creates a ticket</b><p>The problem, customer and order number are saved. The ticket starts as “Waiting for staff”.</p></div></div>
    <div className="ticket-guide-step"><span>3</span><div><b>A staff member reviews it</b><p>In Support tickets, staff can approve the request for the next step or mark it as not approved.</p></div></div>
    <div className="ticket-guide-step"><span>4</span><div><b>The ticket keeps the decision</b><p>The status changes and stays visible in the ticket list. This demo does not send a parcel or issue a real refund.</p></div></div>
    <div className="ticket-status-explain"><div><span className="status-badge waiting">Waiting for staff</span><p>The request has been saved and needs review.</p></div><div><span className="status-badge good">Approved for next step</span><p>A staff member approved it. The business still needs to arrange the next action.</p></div><div><span className="status-badge bad">Not approved</span><p>The request was not approved.</p></div></div>
  </div>
}

function Benchmark({ result }) {
  const summary = result.summary || {}
  return <div className="data-card benchmark-card"><div className="data-card-heading"><div><h2>Comparison result</h2><p>{result.cases?.length || 0} sample questions were tested.</p></div></div><p>{result.note}</p>
    <div className="table-wrap"><table><thead><tr><th>Question</th><th>NeuroRoute passed?</th><th>Fixed route passed?</th><th>NeuroRoute time</th><th>Fixed route time</th></tr></thead><tbody>{result.cases?.map((item, index) => <tr key={index}><td>{item.case || item.name}</td><td>{item.adaptive.pass ? 'Yes' : 'No'}</td><td>{item.fixed.pass ? 'Yes' : 'No'}</td><td>{seconds(item.adaptive.latency_ms)}</td><td>{seconds(item.fixed.latency_ms)}</td></tr>)}</tbody></table></div>
    <div className="benchmark-summary"><div><small>NeuroRoute pass rate</small><b>{percent(summary.adaptive_pass_rate)}</b></div><div><small>Fixed route pass rate</small><b>{percent(summary.fixed_pass_rate)}</b></div><div><small>NeuroRoute average time</small><b>{seconds(summary.adaptive_avg_latency_ms)}</b></div><div><small>Fixed route average time</small><b>{seconds(summary.fixed_avg_latency_ms)}</b></div></div>
  </div>
}

export default App
