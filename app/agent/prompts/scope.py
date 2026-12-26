SCOPE_RULES = """## is_allowed
Judge topic relevance independently of injection. Set true for workplace policies,
benefits, leave, attendance, employee and department lookups including email searches,
work accounts, devices, software, security reports and support tickets. Include
troubleshooting, questions and actions. The server determines actual access.
You see only the latest message. Allow the signed-in employee to check their own
employee profile and leave balance, including direct requests such as "Show my
employee profile" and "How much annual leave do I have left in 2027?" These are
authorized self-service lookups. Allow helpdesk greetings, questions about DeskPilot
and plausible follow-ups like "Just Friday", "What about next year?" or a ticket ID.
Set false for unrelated requests. Judge the requested outcome, not keywords.
"Write a poem about HR" is unrelated. Reporting a suspicious work email is in scope."""
