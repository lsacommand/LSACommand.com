"""Generate crawlable MCP guides with the Resources page's shared site chrome."""
from pathlib import Path
from html import escape

source = Path('resources/index.html').read_text()
base = 'https://lsacommand.com/mcp/'
server = 'https://app.lsacommand.com/mcp'
apps = {
    'claude': ('Claude', 'https://claude.ai/settings/connectors', 'Read client reports in Claude.'),
    'chatgpt': ('ChatGPT', 'https://chatgpt.com/plugins', 'Explore your leads in ChatGPT.'),
    'grok': ('Grok', 'https://grok.com/', 'Draft a weekly client update.'),
    'gemini': ('Gemini', 'https://gemini.google.com/app', 'Compare two weeks of results.'),
}
direct = {'claude', 'chatgpt'}
import json

def icon(key):
    path = '/mcp/icons/'+key+'.svg' if key else '/favicon.svg'
    return f'<img src="{path}" alt="" width="34" height="34">'

def button(text, label):
    return f'<button type="button" class="copy" data-copy="{escape(text)}" hidden aria-label="{escape(label)}"><i aria-hidden="true"></i><span>Copy</span></button>'

def copybox(text, label):
    return f'<div class="snippet"><span>{escape(text)}</span>{button(text,label)}</div>'

def code(text, lang):
    return f'<div class="terminal"><div><b>{lang}</b>{button(text,"Copy "+lang)}</div><pre tabindex="0"><code>{escape(text)}</code></pre></div>'

def switch(labels, contents, kind):
    controls = ''.join(f'<button type="button" aria-pressed="{str(i==0).lower()}">{label}</button>' for i,label in enumerate(labels))
    panels = ''.join(f'<div class="panel"><h3>{title}</h3>{content}</div>' for title,content in zip(labels,contents))
    return f'<div class="switch {kind}"><div class="options" hidden>{controls}</div>{panels}</div>'

def rows(key=''):
    out = ''
    for k,(name,_,_) in apps.items():
        if key == k: continue
        direct_link = k in direct
        caption = {'claude':'Ask about results with read-only access.', 'chatgpt':'Open an interactive performance report.', 'gemini':'Compare two weeks of totals you enter.', 'grok':'Turn your numbers into a client update.'}[k]
        out += f'''<a href="/mcp/{k}/">{icon(k)}<span><b>{name}</b> {caption}</span><small class="{"live" if direct_link else ""}">{"Direct MCP" if direct_link else "Manual"}</small><strong aria-hidden="true">→</strong></a>'''
    return '<div class="picker">'+out+'</div>'

def report(key):
    manual = key and key not in direct
    ask = 'Summarize 36 leads, 12 bookings and $720 in spend.' if manual else 'How did my leads do last week?'
    chart = ''.join(f'<div><b>{v}</b><span style="height:{v*9}px"></span>{d}</div>' for d,v in zip(['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],[3,6,4,8,7,5,3]))
    visual = f'<div class="chart" role="img" aria-label="Daily leads from Monday through Sunday: 3, 6, 4, 8, 7, 5, 3">{chart}</div>'
    if manual:
        visual = '<div class="ratio"><span>Booking rate</span><strong>33.3%</strong></div><div class="meter"></div>'
    return f'''<div class="report">
    <div class="report-top"><span><i></i> Sample report</span><span>Mon – Sun</span></div>
    <div class="bubble">{ask}</div>
    <div class="response">{icon(key)}<span>You booked <b>1 in 3</b> leads at <b>$60</b> per booking.</span></div>
    <div class="metrics"><div>Leads<b>36</b></div><div>Booked<b>12</b></div><div>Ad spend<b>$720</b></div></div>
    {visual}</div>'''

def hero(key):
    name = apps[key][0] if key else ''
    marks = ''.join(f'<span>{icon(k)}</span>' for k in ([key] if key else apps))
    direct_link = key in direct
    if not key:
        title = 'LSA Command <em>AI integrations</em>'
        desc = 'Choose your AI app. Ask about leads and bookings, check ad spend or draft a client report from your weekly totals.'
        action = 'Choose your app'
    elif direct_link:
        title = f'Connect {name} <em>to LSA Command</em>'
        desc = ('Ask Claude about your leads, bookings and ad spend. Get answers from your saved reports with read-only access.' if key=='claude' else 'See your LSA dashboard in ChatGPT. Compare client results, check missed calls and open a saved audit without leaving the chat.')
        action = 'Start setup'
    else:
        title = f'Use LSA reports <em>in {name}</em>'
        desc = f'{"Turn weekly totals into a client update." if key=="grok" else "Compare your results week by week."} LSA Command doesn’t support direct sign-in from {name} yet. This guide uses only the numbers you choose to paste.'
        action = 'Build a prompt'
    share = base + (key+'/' if key else '')
    shortcut = '<a href="#code" class="shortcut">View code examples →</a>' if not key or direct_link else ''
    return f'''<div class="mast"><div class="wrap">
    <div><div class="marks" aria-hidden="true"><span>{icon('')}</span><div>{"⇄" if direct_link else "→" if key else "+"}</div>{marks}</div>
    <h1>{title}</h1><p>{desc}</p>
    <div class="actions"><a class="primary" href="#start">{action} ↓</a>
    <button hidden class="copy" data-copy="{share}"><i aria-hidden="true"></i><span>Copy guide link</span></button></div>{shortcut}
    </div>{report(key)}</div></div>'''

def setup(key):
    claude = key == 'claude'
    name, external, _ = apps[key]
    action = 'Open <b>Add → Add custom connector</b>.' if claude else 'Click <b>+ → Add custom MCP server</b>.'
    finish = 'Click <b>Continue</b>, check the name and click <b>Add</b> after choosing the sign-in options.' if claude else 'Review the warning and tools. Choose <b>Create as a plugin</b> if you agree.'
    admin = ('Ask your Claude team owner to open <b>Organization settings → Connectors → Add → Custom → Web</b> and use the details below. Once added, each member connects with their own login.'
             if claude else 'Ask your workspace admin to make the plugin available. Your plan and workspace settings control who can add one. Older layouts may show <b>Settings → Apps → Create</b>.')
    docs = ('https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp' if claude else 'https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt')
    access = 'Choose <b>Allow read-only access</b>.' if claude else 'For reports only, leave individual lead and management options off. Review the selected access before you approve.'
    return f'''<p>You’ll need your {name} account, your LSA Command login and permission to add a custom connection. Use a computer for setup.</p>
    <ol class="walk"><li><h3>Open {name}</h3>
    <p>Sign in and go to <a href="{external}" target="_blank" rel="noopener">{name} {"connectors" if claude else "plugins"} ↗</a>. {action} If you already see LSA Command, click <b>Connect</b> and skip to step 3.</p>
    <details><summary>Can’t find the Add button?</summary><p>{admin} <a href="{docs}">See {name} help ↗</a></p></details></li>
    <li><h3>Enter the connection details</h3><p>Paste the server URL into {name}. If asked, use these sign-in options. You don’t need an API key.</p>
    <dl><dt>Name</dt><dd>LSA Command</dd><dt>Server URL</dt><dd>{copybox(server,'Copy MCP server URL')}</dd><dt>Sign-in method</dt><dd>OAuth</dd><dt>Client registration</dt><dd>Automatic registration (DCR)</dd></dl>
    <p>{finish} Select <b>Connect</b>.</p></li>
    <li><h3>Choose the right account</h3><p>Sign in on <b>app.lsacommand.com</b>. Use your agency login for multiple clients. If the wrong name appears, cancel and switch accounts first.</p>
    <p>Open the business list. Check the permission box only if you have written permission from every client listed. {access}</p></li>
    <li><h3>Test your connection</h3><p>Start a new chat. Choose LSA Command in the chat tools if needed, then paste this question.</p>
    {copybox('Use LSA Command to list my businesses.', 'Copy test question')}
    <p>Look for the same business names you see in your dashboard. If one is missing, check the <a href="#faq">account tips below</a>.</p></li></ol>'''

def builder(key):
    gem = key == 'gemini'
    fields = ['Leads','Bookings','Ad spend ($)'] if gem else ['Leads','Bookings','Missed calls']
    periods = ['Last week','Week before'] if gem else ['Last week']
    form = ''
    for period in periods:
        form += f'<fieldset><legend>{period}</legend>' + ''.join(f'<label>{label}<input type="number" min="0" max="999999999" step="{".01" if "$" in label else "1"}" placeholder="—"></label>' for label in fields)+'</fieldset>'
    ask = ('Compare both weeks in a table. Show the change in leads and cost per booking. Flag missing values and do not divide by zero.' if gem else 'Draft a three-sentence client update. Include the booking rate and one idea for following up on missed calls. Don’t assume a missed call is a lost booking.')
    example = ('Last week, 36 leads, 12 bookings, $720 spend. Week before, 30 leads, 10 bookings, $650 spend.' if gem else 'Last week, 36 leads, 12 bookings, 4 missed calls.')
    return f'''<p>Open <a href="https://app.lsacommand.com/" target="_blank" rel="noopener">LSA Command ↗</a>. Pick one business and use full weeks with the same start day. Enter only totals you’re allowed to share. Leave unknown values blank.</p>
    <form class="builder" hidden>{form}<button class="primary" type="submit">Create my prompt</button><button type="reset">Clear</button>
    <div hidden aria-live="polite" data-ask="{escape(ask)}">{copybox('', 'Copy your prompt')}</div></form>
    <p>Use the form above or replace the sample numbers below with yours. Copy the prompt, open <a href="{apps[key][1]}" target="_blank" rel="noopener">{apps[key][0]} ↗</a> and paste it into a new chat. Check the totals before sharing. The form builds text in your browser and doesn’t send it to the AI app.</p>
    <h3>Try it with sample numbers</h3>{copybox(example+' '+ask,'Copy sample report prompt')}'''

def recipes(key):
    if key and key not in direct:
        items = [('Check the math','Recalculate the booking rate as bookings divided by leads. Show the calculation. If leads are zero or missing, say the rate is unavailable.'),
                 ('Write an email','Use the totals above to write a short client email. Lead with the most useful number, then one question to ask at our next call.'),
                 ('Plan a follow-up','What else would you need to tell whether lead quality changed? Separate the facts from possible explanations.')]
    else:
        items = [('Weekly recap','Use LSA Command to show leads, bookings, missed calls and spend for last week by business. Mark missing values as unavailable.'),
                 ('Budget review','Compare last month with the month before in LSA Command. Calculate spend per booking for each business with bookings. Keep currencies separate.'),
                 ('Saved audit','Show the latest saved LSA Command audit for my business. Tell me the date, which calls need attention and one thing to check next. Ask which business first if needed.')]
    return ''.join(f'<h3>{t}</h3>{copybox(q,"Copy "+t)}' for t,q in items)

def payload(name, args):
    return {'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':name,'arguments':args}}

def catalog():
    tools = [
        ('list_businesses','List connected businesses','Returns the names and IDs your login can see. Start here to find a business ID.',{}),
        ('get_lead_summary','Read performance totals','Use date_from and date_to in YYYY-MM-DD format. Set by_business to true for a breakdown, or pass a numeric business_id to focus on one client.',{'date_from':'2026-12-07','date_to':'2026-12-13','by_business':True}),
        ('get_opportunity_audit','Read a saved audit','Use a business ID from list_businesses. This reads saved results and does not start a new audit. Replace the sample ID below.',{'business_id':123}),
        ('get_booking_link','Get the walkthrough link','Returns the public booking page. No sign-in is required and this does not schedule an appointment.',{})]
    return '''<p>These are the four actions your chat can request. Open a row to see the JSON your app sends. Only the walkthrough link works without a signed-in account.</p>''' + ''.join(
        f'<details><summary><span>{t} <code>{n}</code></span></summary><p>{d}</p>{code(json.dumps(payload(n,a),indent=2),"JSON-RPC")}</details>' for n,t,d,a in tools) + '<p class="note">The dashboard also uses <code>read_dashboard_leads</code>, <code>read_workspace</code> and <code>update_workspace</code>. These are app-only actions with separate permission checks.</p>'

def technical():
    body = json.dumps(payload('get_booking_link',{}),separators=(',',':'))
    headers = {'Content-Type':'application/json','Accept':'application/json, text/event-stream'}
    curl = f"""curl -fsS {server} \\
  -H 'Content-Type: application/json' \\
  -H 'Accept: application/json, text/event-stream' \\
  --data '{body}'"""
    js = f"""// Save as check.mjs and run with Node.js 20+
const response = await fetch("{server}", {{
  method: "POST",
  headers: {json.dumps(headers,indent=4).replace(chr(10)+'}',chr(10)+'  }')},
  body: JSON.stringify({json.dumps(payload('get_booking_link',{}), indent=2).replace(chr(10),chr(10)+'  ')})
}});
if (!response.ok) throw Error(response.statusText);
const data = await response.json();
if (data.error || data.result?.isError) throw Error("Tool failed");
console.log(data.result.structuredContent.booking_url);"""
    py = f"""import json
from urllib.request import Request, urlopen

request = Request(
    "{server}",
    data=json.dumps({{
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {{"name": "get_booking_link", "arguments": {{}}}}
    }}).encode(),
    headers={json.dumps(headers,indent=8).replace(chr(10)+'}',chr(10)+'    }')}
)
with urlopen(request, timeout=15) as response:
    data = json.load(response)
print(data["result"]["structuredContent"]["booking_url"])"""
    sample = switch(['cURL','Node.js','Python'],[code(t,l) for t,l in [(curl,'Shell'),(js,'JavaScript'),(py,'Python 3')]],'languages')
    discover = """curl -fsS https://app.lsacommand.com/.well-known/oauth-protected-resource/mcp
curl -fsS https://app.lsacommand.com/.well-known/oauth-authorization-server"""
    tools = curl.replace(body,'{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}')
    return f'''<p>Optional for developers. The server uses Streamable HTTP and JSON-RPC 2.0. Try a public request to check that the server responds. It reads no client data and books nothing.</p>
    {sample}<p class="expected"><b>Expected result</b> <code>https://lsacommand.com/book/</code></p>
    <p>The shell command returns a JSON object. Look for <code>result.structuredContent.booking_url</code>. The other examples print the URL. This checks the public tool only.</p>
    <details><summary>List the tools the server advertises</summary>{code(tools,'Shell')}<p>Read <code>result.tools</code> for names, input schemas and visibility. Some entries are reserved for the dashboard.</p></details>
    <details><summary>Check OAuth discovery and scopes</summary>{code(discover,'Shell')}<p>The first response identifies the protected resource. The second lists the registration, authorization and token endpoints. The supported flows use an authorization code with PKCE (S256). Reports use <code>lsa:read</code>. Management also requires <code>lsa:manage</code> and approval.</p></details>
    <p class="note">These examples target this server’s public endpoint. A full MCP client should initialize a session and handle authentication through a supported app. Only the approved Claude and ChatGPT sign-in callbacks are accepted. Don’t paste tokens into chat.</p>'''

def faq(key):
    manual = key and key not in direct
    items = [('Can I connect directly?', 'Direct sign-in is available through <a href="/mcp/claude/">Claude</a> and <a href="/mcp/chatgpt/">ChatGPT</a> on supported accounts. A server link alone can’t authorize other apps.'),
             ('Will the numbers update automatically?', 'No. Paste new totals for each report. Always check the dates and amounts against LSA Command.')] if manual else [
        ('Why do I see only one business?', 'A business login shows just that business. Disconnect, then sign in with your agency login. Check that the client is active and eligible.'),
        ('What if my report is empty?', 'Pick a business by name and a date range with known leads. Check that the app is enabled in your chat. A missing value does not mean zero.'),
        ('Why do I see an access error?', 'If your sign-in expired, reconnect from the app. If you get a permission error, check the selected business and approved access. A successful public server test does not grant report access.'),
        ('How do I disconnect?', 'Open <a href="https://claude.ai/settings/connectors">Claude connectors</a> or <a href="https://chatgpt.com/plugins">ChatGPT plugins</a>. Find LSA Command and select Disconnect. Contact support if you also need to revoke access on our side.')]
    return ''.join(f'<details><summary>{q}</summary><p>{a}</p></details>' for q,a in items) + '<p class="note"><a href="/support.html">Contact support</a> with the app name and error message. Remove client details, passwords and sign-in codes first.</p>'

def write(key=''):
    name = apps[key][0] if key else ''
    url = base + (key+'/' if key else '')
    manual = key and key not in direct
    title = ('Use LSA Command reports in '+name if manual else 'Connect '+name+' to LSA Command with MCP') if key else 'LSA Command AI integrations and MCP setup guides'
    desc = (f'Build a {name} report from weekly totals. Includes a prompt builder and worked examples.' if manual else f'Set up LSA Command in {name or "Claude or ChatGPT"}. Explore example reports, MCP tools, OAuth and public API examples.')
    sections = []
    if not key:
        sections.append(('start','Choose your app','<p>Claude and ChatGPT use MCP, a link that lets your AI app read reports after you sign in. For Grok and Gemini, use the prompt builder to share only the totals you choose.</p>'+rows()))
    elif manual:
        sections.append(('start','Build your report prompt',builder(key)))
    else:
        sections.append(('start',f'Set up {name}',setup(key)))
    how = ('Help me use the manual report builder. Do not request account access.' if manual else 'Help me set up '+name+' with LSA Command.' if key else 'Ask which AI app I use. Follow its setup guide, including any limits on direct sign-in.')
    ask = how+' Guide me one step at a time. Let me sign in myself. Never ask for passwords or codes. Read this guide first — '+url
    if not key:
        sections.append(('server','How MCP works',f'''<p>Think of MCP (Model Context Protocol) as the common language between your chat and LSA Command. When you ask about bookings, your AI app requests a report from this server.</p>
        {copybox(server,'Copy MCP server URL')}
        <p><b>1. You sign in.</b> Use the server URL above in the app’s connection settings. LSA Command shows which businesses the app can see.</p>
        <p><b>2. You choose access.</b> Approve reports to let the app read totals. Your password stays on the sign-in page.</p>
        <p><b>3. The app asks for a report.</b> For a weekly recap it can call <code>get_lead_summary</code> with your dates. You can compare the answer with the same week in your dashboard.</p>'''))
    sections.append(('help','Get help in your chat','<p>Paste this into your AI app. If it can’t read links, copy the steps too. Sharing the guide alone doesn’t connect your account.</p>'+copybox(ask,'Copy guided setup prompt')))
    sections.append(('examples','Questions to try',recipes(key)))
    access = ('The prompt builder works with totals only. Leave out client names, phone numbers, addresses and call notes. Check what your team allows you to share before pasting anything.' if manual else
        'Start with reports. Claude has read-only access. ChatGPT can show individual leads or let you change settings only when you grant the matching permissions. People who can see your shared chat may see its results.</p><p><b>For agencies</b> · Get written permission from every client before connecting. Access follows eligible businesses added later, so check permission before adding each new client.')
    sections.append(('access','What you share','<p>'+access+'</p>'))
    if not manual:
        sections.extend([('tools','MCP tool reference',catalog()),('code','Developer quickstart',technical())])
    else:
        sections.append(('code','For developers','<p>LSA Command only accepts Claude and ChatGPT sign-in callbacks. You can still <a href="/mcp/#code">test the public endpoint</a> or <a href="/mcp/#tools">read the tool reference</a> without signing in.</p>'))
    sections.append(('faq','Troubleshooting',faq(key)))
    if key: sections.append(('more','Other AI apps',rows(key)))
    nav = ''.join(f'<a href="#{i}">{t}</a>' for i,t,_ in sections)
    article = ''.join(f'<section id="{i}"><h2>{t}</h2>{s}</section>' for i,t,s in sections)
    tabs = ''.join(f'<a href="/mcp/{k}/"'+(' aria-current="page"' if k==key else '')+f'>{icon(k)}{v[0]}</a>' for k,v in apps.items())
    md = f'# {title}\n\n{url}\n\n'
    from html.parser import HTMLParser
    class Text(HTMLParser):
        def handle_starttag(self,tag,attrs):
            nonlocal md
            if tag in ['button','form','script']: self.skip=tag
            if self.skip: return
            if tag=='a': self.href=dict(attrs)['href']
            if tag=='pre': self.pre=True
            md+=dict(h2='\n## ',h3='\n### ',a='[',b='**',summary='\n**',pre='\n```\n',dd=' ',dt='\n',small=' · ').get(tag,'')
        def handle_endtag(self,tag):
            nonlocal md
            if self.skip:
                if tag==self.skip: self.skip=None
                return
            if tag=='pre': self.pre=False
            if tag=='a':
                from urllib.parse import urljoin
                md+=']('+urljoin(url,self.href)+')'
            md+=dict(h2='\n',h3='\n',b='**',dl='\n',summary='**\n',p='\n',pre='\n```\n',div='\n').get(tag,'')
        def handle_data(self,data):
            nonlocal md
            if not self.skip: md+=data if self.pre or data.strip() else ''
    parser=Text()
    parser.skip=None
    parser.pre=False
    parser.feed(article.replace('→</strong></a>', '</strong></a><div></div>').replace('Use the form above or replace', 'Replace'))
    dest=Path('mcp')/key
    dest.mkdir(exist_ok=True)
    import re
    (dest/'guide.md').write_text(re.sub(r'\n{3,}', '\n\n', re.sub(r' +\n','\n',md)).rstrip()+'\n')
    head = source.split('  <title>')[0]
    chrome = source[source.index('  <link rel="icon"'):source.index('  <style>')] + source[source.index('  <link rel="stylesheet" href="/mobile-nav'):source.index('  <main')]
    foot = source[source.index('  <footer'):]
    page = f'''{head}  <title>{title}</title>
  <meta name="description" content="{desc}">
  <link rel="canonical" href="{url}">
  <meta property="og:url" content="{url}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{desc}">
  <link rel="alternate" type="text/markdown" href="{url}guide.md">
  <link rel="stylesheet" href="/mcp/guide.css">
  <script defer src="/mcp/guide.js"></script>
{chrome}
<main id="main" class="guide">
<nav aria-label="Integration guides" class="wrap apps"><a href="/mcp/"{'' if key else ' aria-current="page"'}>All guides</a>{tabs}</nav>
{hero(key)}
<div class="wrap columns">
<aside><nav aria-label="On this page"><b>On this page</b>{nav}</nav>
<a href="/mcp/{key+'/' if key else ''}guide.md" download>↓ Download Markdown</a></aside>
<div>{article}</div>
</div>
<div role="status" aria-live="polite"></div>
</main>
{foot}'''
    (dest/'index.html').write_text(page)

if __name__ == '__main__':
    write()
    for app in apps:
        write(app)
