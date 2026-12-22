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

def copybox(value, label):
    return f'<div class="clip"><span>{escape(value)}</span><button hidden type="button" aria-label="{label}">Copy</button></div>'

def handoff(url, name=''):
    intro = f'Help me use LSA Command with {name}' if name else 'Ask which AI app I use, then help me follow the matching LSA Command guide'
    prompt = f'{intro}. Show me one step at a time. Let me sign in myself. Never ask for passwords or codes. Use this guide — {url}'
    return f'''<aside><h2>Want help as you go?</h2>
<p>Paste this into a new chat. If your app can’t open links, paste the steps from this page too.</p>
{copybox(prompt, 'Copy setup prompt')}
<p class="small">Sharing this guide gives no one access to your account.</p></aside>'''

def steps(items):
    return '<ol class="walk">' + ''.join(f'<li><h2>{title}</h2>{body}</li>' for title, body in items) + '</ol>'

def questions(items):
    return '<section class="faq"><h2>Common questions</h2>' + ''.join(
        f'<details><summary>{q}</summary><p>{a}</p></details>' for q,a in items) + '</section>'

def guide(key):
    name, external, _ = apps[key]
    claude = key == 'claude'
    first = 'Open Claude connectors' if claude else 'Open ChatGPT plugins'
    action = 'Click <b>Add</b>, then <b>Add custom connector</b>.' if claude else 'Click the <b>+</b> button, then <b>Add custom MCP server</b>.'
    finish = 'Click <b>Continue</b>. Check that the name is <b>LSA Command</b>.' if claude else 'Use <b>LSA Command</b> as the name.'
    create = 'Click <b>Add</b>.' if claude else 'Read the warning and review the tools. Choose <b>Create as a plugin</b> if you agree.'
    admin = ('Ask your Claude team owner to open <b>Organization settings → Connectors → Add → Custom → Web</b> and use the server URL in step 2. Once it’s available, click <b>Connect</b> with your own login.'
             if claude else 'Your plan or workspace may limit custom plugins. Ask your workspace admin to add LSA Command and make it available to you. If your workspace still uses Apps, look for <b>Settings → Apps → Create</b>.')
    docs = ('https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp' if claude else 'https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt')
    access = 'Choose <b>Allow read-only access</b>. Claude can read reports but can’t change your ads.' if claude else 'For reports only, leave the boxes for individual leads and business settings off. Approve only the access you want to grant.'
    return steps([
        (f'Open {name} on your computer', f'<p>Sign in to {name}. {action} If you already see LSA Command, click <b>Connect</b> and go to step 3.</p><a class="launch" target="_blank" rel="noopener" href="{external}">{first} ↗</a><details><summary>Can’t add it?</summary><p>{admin} <a href="{docs}">{name} setup help</a></p></details>'),
        ('Add LSA Command', f'<p>Copy this link and paste it in the <b>Server URL</b> box.</p>{copybox(server,"Copy server URL")}<p>{finish} If asked, choose <b>OAuth</b>, then <b>Automatic registration (DCR)</b>. You don’t need an API key. {create} Select <b>Connect</b>.</p>'),
        ('Check your account', f'<p>Sign in on <b>app.lsacommand.com</b>. Use your agency login to see all your clients. If you see the wrong account, cancel and switch accounts first.</p><p>Review the list. Only check the permission box if you have written permission from every client listed. Access follows your agency’s eligible businesses, including future additions.</p><p>{access}</p>'),
        ('Try your first question', f'<p>Start a new chat in {name}. Select LSA Command in the chat tools if needed. Paste this question.</p>{copybox("Use LSA Command to list my businesses.","Copy test question")}<p>Check the names against your dashboard. If they match, try one of the questions below.</p>')]) + '''
<section><h2>Try a report</h2>''' + copybox('Use LSA Command to show leads, bookings and ad spend for each business last week.', 'Copy weekly report question') + copybox('Compare missed calls last week with the week before. Flag missing data instead of treating it as zero.', 'Copy missed calls question') + '</section>' + questions([
        ('Why do I see only one business?', 'A business login shows just that business. Disconnect, then sign in again with your agency account. Only active, eligible clients appear.'),
        ('What if my chat has no results?', 'Check that LSA Command is on in the chat. Name a business and try a date range with known leads. If sign-in expired, click Connect again.'),
        ('How do I stop sharing?', f'Open <a href="{external}">your {name} settings</a>, find LSA Command and select Disconnect. For help revoking access, <a href="/support.html">contact LSA Command</a>.')])

def manual(key):
    name, external, _ = apps[key]
    prompt = ('Write a short client update. Last week we had [ ] leads, [ ] bookings and [ ] missed calls. Suggest one follow-up. Use only these numbers.' if key == 'grok' else
              'Compare two weeks in a table. Last week we had [ ] leads and [ ] bookings. The week before we had [ ] leads and [ ] bookings. Show what changed. Use only these numbers.')
    return steps([
        ('Find your totals', '<p>Open your LSA Command dashboard. Pick one business and check the dates. Use only totals you’re allowed to share. Leave out names, phone numbers, addresses and call notes.</p><a class="launch" target="_blank" rel="noopener" href="https://app.lsacommand.com/">Open LSA Command ↗</a>'),
        (f'Give {name} the numbers', f'<p>Copy this example into a new chat. Replace each [ ] with a number before you send it. If a number is missing, type “unknown”.</p>{copybox(prompt,"Copy report example")}<a class="launch" target="_blank" rel="noopener" href="{external}">Open {name} ↗</a>'),
        ('Check the answer', f'<p>Compare the numbers and dates with your dashboard before you share the report. {name} can only use what you paste here. Start with fresh totals each time.</p>')]) + questions([
        ('Can I use the MCP link here?', f'LSA Command doesn’t accept a direct sign-in from {name} yet. Never paste passwords or access keys in chat.'),
        ('Which apps can read my reports directly?', 'Follow the <a href="/mcp/claude/">Claude</a> or <a href="/mcp/chatgpt/">ChatGPT</a> guide if your workspace supports custom connections.')])

def home():
    cards = ''.join(f'''<a href="/mcp/{key}/"><small>{"MCP connection" if key in direct else "Manual report"}</small>
<h2>{name}</h2><p>{desc}</p><strong>View guide →</strong></a>''' for key,(name,_,desc) in apps.items())
    return f'''<div class="intro"><div><p class="kicker">AI setup guides</p><h1>Ask about your<br><em>LSA results</em></h1>
<p>Choose your AI app to see how to check leads, bookings and ad spend for your business or agency.</p></div>
<div class="sample"><small>Example conversation</small><p>How many leads did we book last week?</p>
<b>12 of 30 leads turned into bookings.</b><div class="bar"></div><small>40% booked · Sample data</small></div></div>
<h2>Choose your app</h2><div class="choices">{cards}</div>
<div class="split"><div>{questions([
    ('What is MCP?', 'MCP is a way for an AI app to ask LSA Command for reports after you sign in and give permission. Claude and ChatGPT can use this connection on supported accounts.'),
    ('Which link should I share?', 'Use “Copy guide link” to share these instructions. The server URL inside a guide goes in the app’s setup box. A link alone can’t sign you in.'),
    ('Can I connect an agency?', 'Yes. Use the agency login and check the list before you approve. Get written permission from each client before you share their reports.')])}</div>{handoff(base)}</div>'''

def write(key=''):
    path = (key + '/') if key else ''
    url = base + path
    name = apps[key][0] if key else ''
    title = 'LSA Command AI guides for Claude, ChatGPT, Grok and Gemini'
    desc = 'Choose an AI app to review Google Local Services Ads leads, bookings and spend. Get setup steps, example questions and help for agencies.'
    if key:
        if key in direct:
            title = f'Connect LSA Command to {name}'
            desc = f'Ask {name} about leads, bookings and ad spend. You’ll need an active LSA Command account and permission to add a custom connection.'
        else:
            title = f'Use LSA Command reports in {name}'
            desc = f'Direct sign-in to LSA Command from {name} isn’t available yet. You can still use a few totals from your dashboard to {apps[key][2].lower()}'
        links = ''.join(f'<a href="/mcp/{k}/"' + (' aria-current="page"' if k==key else '') + f'>{v[0]}</a>' for k,v in apps.items())
        content = f'''<nav class="tabs" aria-label="AI guides">{links}</nav>
<div class="split"><div><p class="kicker">{"MCP connection" if key in direct else "Manual report"}</p><h1>{title}</h1>
<p class="introtext">{desc}</p>{guide(key) if key in direct else manual(key)}</div>{handoff(url,name)}</div>'''
    else:
        content = home()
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
  <link rel="stylesheet" href="/mcp/guide.css">
  <script defer src="/mcp/guide.js"></script>
{chrome}  <main id="main" class="container mcp">
<div class="trail"><nav aria-label="Breadcrumb"><a href="/resources/">Resources</a> / {"<a href='/mcp/'>AI guides</a> / "+name if key else "AI guides"}</nav>
<button hidden type="button" data-url="{url}">Copy guide link</button></div>
{content}
<p class="help">Still stuck? <a href="/support.html">Ask LSA Command for help</a>. Please leave passwords and sign-in codes out of your message.</p>
</main>
{foot}'''
    dest = Path('mcp') / key
    dest.mkdir(exist_ok=True)
    (dest/'index.html').write_text(page)

if __name__ == '__main__':
    write()
    for app in apps:
        write(app)
