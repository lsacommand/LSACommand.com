# Connect ChatGPT to LSA Command with MCP

https://lsacommand.com/mcp/chatgpt/

## Set up ChatGPT
You’ll need your ChatGPT account, your LSA Command login and permission to add a custom connection. Use a computer for setup.

### Open ChatGPT
Sign in and go to [ChatGPT plugins ↗](https://chatgpt.com/plugins). Click **+ → Add custom MCP server**. If you already see LSA Command, click **Connect** and skip to step 3.

**Can’t find the Add button?**
Ask your workspace admin to make the plugin available. Your plan and workspace settings control who can add one. Older layouts may show **Settings → Apps → Create**. [See ChatGPT help ↗](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)

### Enter the connection details
Paste the server URL into ChatGPT. If asked, use these sign-in options. You don’t need an API key.

Name LSA Command
Server URL https://app.lsacommand.com/mcp

Sign-in method OAuth
Client registration Automatic registration (DCR)
Review the warning and tools. Choose **Create as a plugin** if you agree. Select **Connect**.

### Choose the right account
Sign in on **app.lsacommand.com**. Use your agency login for multiple clients. If the wrong name appears, cancel and switch accounts first.
Open the business list. Check the permission box only if you have written permission from every client listed. For reports only, leave individual lead and management options off. Review the selected access before you approve.

### Test your connection
Start a new chat. Choose LSA Command in the chat tools if needed, then paste this question.
Use LSA Command to list my businesses.
Look for the same business names you see in your dashboard. If one is missing, check the [account tips below](https://lsacommand.com/mcp/chatgpt/#faq).

## Get help in your chat
Paste this into your AI app. If it can’t read links, copy the steps too. Sharing the guide alone doesn’t connect your account.
Help me set up ChatGPT with LSA Command. Guide me one step at a time. Let me sign in myself. Never ask for passwords or codes. Read this guide first — https://lsacommand.com/mcp/chatgpt/

## Questions to try

### Weekly recap
Use LSA Command to show leads, bookings, missed calls and spend for last week by business. Mark missing values as unavailable.

### Budget review
Compare last month with the month before in LSA Command. Calculate spend per booking for each business with bookings. Keep currencies separate.

### Saved audit
Show the latest saved LSA Command audit for my business. Tell me the date, which calls need attention and one thing to check next. Ask which business first if needed.

## What you share
Start with reports. Claude has read-only access. ChatGPT can show individual leads or let you change settings only when you grant the matching permissions. People who can see your shared chat may see its results.
**For agencies** · Get written permission from every client before connecting. Access follows eligible businesses added later, so check permission before adding each new client.

## MCP tool reference
These are the four actions your chat can request. Open a row to see the JSON your app sends. Only the walkthrough link works without a signed-in account.

**List connected businesses list_businesses**
Returns the names and IDs your login can see. Start here to find a business ID.
**JSON-RPC**

```
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "list_businesses",
    "arguments": {}
  }
}
```

**Read performance totals get_lead_summary**
Use date_from and date_to in YYYY-MM-DD format. Set by_business to true for a breakdown, or pass a numeric business_id to focus on one client.
**JSON-RPC**

```
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "get_lead_summary",
    "arguments": {
      "date_from": "2026-12-07",
      "date_to": "2026-12-13",
      "by_business": true
    }
  }
}
```

**Read a saved audit get_opportunity_audit**
Use a business ID from list_businesses. This reads saved results and does not start a new audit. Replace the sample ID below.
**JSON-RPC**

```
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "get_opportunity_audit",
    "arguments": {
      "business_id": 123
    }
  }
}
```

**Get the walkthrough link get_booking_link**
Returns the public booking page. No sign-in is required and this does not schedule an appointment.
**JSON-RPC**

```
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "get_booking_link",
    "arguments": {}
  }
}
```

The dashboard also uses read_dashboard_leads, read_workspace and update_workspace. These are app-only actions with separate permission checks.

## Developer quickstart
Optional for developers. The server uses Streamable HTTP and JSON-RPC 2.0. Try a public request to check that the server responds. It reads no client data and books nothing.

### cURL
**Shell**

```
curl -fsS https://app.lsacommand.com/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_booking_link","arguments":{}}}'
```

### Node.js
**JavaScript**

```
// Save as check.mjs and run with Node.js 20+
const response = await fetch("https://app.lsacommand.com/mcp", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream"
  },
  body: JSON.stringify({
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {
      "name": "get_booking_link",
      "arguments": {}
    }
  })
});
if (!response.ok) throw Error(response.statusText);
const data = await response.json();
if (data.error || data.result?.isError) throw Error("Tool failed");
console.log(data.result.structuredContent.booking_url);
```

### Python
**Python 3**

```
import json
from urllib.request import Request, urlopen

request = Request(
    "https://app.lsacommand.com/mcp",
    data=json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "get_booking_link", "arguments": {}}
    }).encode(),
    headers={
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream"
    }
)
with urlopen(request, timeout=15) as response:
    data = json.load(response)
print(data["result"]["structuredContent"]["booking_url"])
```

**Expected result**https://lsacommand.com/book/
The shell command returns a JSON object. Look for result.structuredContent.booking_url. The other examples print the URL. This checks the public tool only.

**List the tools the server advertises**
**Shell**

```
curl -fsS https://app.lsacommand.com/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
```

Read result.tools for names, input schemas and visibility. Some entries are reserved for the dashboard.

**Check OAuth discovery and scopes**
**Shell**

```
curl -fsS https://app.lsacommand.com/.well-known/oauth-protected-resource/mcp
curl -fsS https://app.lsacommand.com/.well-known/oauth-authorization-server
```

The first response identifies the protected resource. The second lists the registration, authorization and token endpoints. The supported flows use an authorization code with PKCE (S256). Reports use lsa:read. Management also requires lsa:manage and approval.
These examples target this server’s public endpoint. A full MCP client should initialize a session and handle authentication through a supported app. Only the approved Claude and ChatGPT sign-in callbacks are accepted. Don’t paste tokens into chat.

## Troubleshooting

**Why do I see only one business?**
A business login shows just that business. Disconnect, then sign in with your agency login. Check that the client is active and eligible.

**What if my report is empty?**
Pick a business by name and a date range with known leads. Check that the app is enabled in your chat. A missing value does not mean zero.

**Why do I see an access error?**
If your sign-in expired, reconnect from the app. If you get a permission error, check the selected business and approved access. A successful public server test does not grant report access.

**How do I disconnect?**
Open [Claude connectors](https://claude.ai/settings/connectors) or [ChatGPT plugins](https://chatgpt.com/plugins). Find LSA Command and select Disconnect. Contact support if you also need to revoke access on our side.
[Contact support](https://lsacommand.com/support.html) with the app name and error message. Remove client details, passwords and sign-in codes first.

## Other AI apps
[**Claude** Ask about results with read-only access. · Direct MCP](https://lsacommand.com/mcp/claude/)
[**Grok** Turn your numbers into a client update. · Manual](https://lsacommand.com/mcp/grok/)
[**Gemini** Compare two weeks of totals you enter. · Manual](https://lsacommand.com/mcp/gemini/)
