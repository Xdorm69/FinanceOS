# Personal Finance & UPI Expense Tracker

## Project Vision

Build a personal finance management and automation system that helps me understand, track, and improve how I manage my money. This should eventually become my personal Finance OS: a system that automatically understands my income and expenses, tracks my spending habits, helps me budget, provides useful financial insights, and automates repetitive financial tasks.

I am a third-year Computer Science student specializing in AI/ML. I want to build this as a serious software engineering project while learning the underlying concepts. I prefer a hybrid approach combining Python code with automation tools rather than relying entirely on no-code platforms.

## My Current Financial Situation

- I live in India.
- I primarily make payments through UPI.
- My current source of income is an allowance from my family.
- I currently use a bank account and can download its transaction statement in CSV format.
- In the future, I expect to start earning through internships or a job, and eventually manage my own living expenses after moving out.
- The system should support this transition without requiring a complete redesign.

## What I Want the System to Do

### 1. Automatic Expense Tracking

I want to import bank statements and automatically identify and organize transactions. The system should understand transaction dates, amounts, descriptions, merchants, debit and credit direction, and payment methods where available.

It should distinguish actual expenses from income, refunds, transfers between my own accounts, cash withdrawals, reversals, and other transaction types. It must not treat every debit as an expense or every credit as income.

I should be able to correct incorrect classifications and categories manually, with my corrections taking precedence over automatic rules in future processing where appropriate.

### 2. Automatic Expense Categorization

Transactions should be organized into meaningful categories, such as:

- Food and groceries
- Transportation
- Shopping
- Entertainment
- Education
- Bills and utilities
- Health
- Personal expenses
- Subscriptions
- Travel
- Transfers
- Uncategorized

The system should be able to recognize merchants and transaction descriptions using explainable rules initially. It should identify uncertain transactions instead of pretending to know their categories.

### 3. Financial Analytics and Insights

I want to understand my financial behavior through useful summaries and reports, including:

- Total money received and spent.
- Monthly income versus expenses.
- Category-wise spending.
- Daily and weekly spending trends.
- My most frequent merchants and payment destinations, where safely identifiable.
- Allowance received versus allowance spent.
- Remaining available money.
- Month-over-month spending comparisons.
- Refunds, transfers, and cash withdrawals separately.
- Unusual spending patterns and potentially unnecessary expenses.

Insights should be meaningful and actionable rather than just displaying numbers.

### 4. Budget Management

I want to set monthly budgets for categories and track how much of each budget I have consumed. The system should notify me when I approach or exceed a budget limit.

Since I currently receive an allowance, it should also help me plan how much to spend, save, and retain for unexpected expenses.

### 5. Income and Allowance Management

The system should support different income sources, starting with family allowance and eventually including salary, internships, freelance work, and other income.

It should track when money is received and allow me to distinguish regular income from occasional credits and refunds.

### 6. Notifications and Automation

I want to use automation to reduce manual work. Possible features include:

- Notifications when a new statement has been processed.
- Weekly spending summaries.
- Monthly financial reports.
- Budget threshold alerts.
- Reminders for recurring bills and subscriptions.
- Notifications about unusually high expenses.
- A convenient way to manually record cash expenses or transactions that do not appear in bank statements.

Telegram can be considered as an interface for notifications and manual expense entry. n8n can be used for workflow orchestration.

### 7. Future Personal Finance Features

Design the system so it can eventually support:

- Multiple bank accounts.
- Multiple payment methods.
- Cash transactions.
- Recurring expenses and subscriptions.
- Savings goals and emergency funds.
- Salary allocation and financial planning.
- Moving-out expense planning, including rent, utilities, groceries, transportation, and household costs.
- A personal financial dashboard.

These are future capabilities, not requirements to implement all at once.

## Technology Preferences

I am comfortable with Python, Pandas, NumPy, JavaScript/TypeScript, React, Next.js, and backend development. I am interested in learning proper software architecture and production-quality practices.

Technologies that may be appropriate include:

- Python and Pandas for transaction processing and analytics.
- FastAPI for backend services.
- SQLite initially, with PostgreSQL as a possible future database.
- n8n for workflow automation.
- Telegram Bot API for notifications and manual expense entry.
- Next.js and TypeScript for a future dashboard.

These are preferences, not rigid requirements. Choose the simplest architecture that satisfies the project's needs and explain significant technical decisions.

## Data Privacy and Financial Safety

This application handles sensitive personal financial data. Security and privacy are essential.

- Never request or store my UPI PIN, OTP, banking password, or other banking credentials.
- Never scrape banking apps or attempt unauthorized access to banking systems.
- Treat downloaded bank statements as the initial source of transaction data.
- Preserve original statements and never modify raw source files.
- Never expose account numbers, UPI IDs, phone numbers, personal names, or transaction reference IDs in logs, reports, or public repositories.
- Keep personal data, generated databases, exports, and secrets out of Git.
- Use secure authentication and authorization where appropriate.
- Make financial imports traceable and prevent accidental duplicate imports.
- Avoid silently deleting or changing financial records.
- Make important automated classifications reviewable and reversible.

## My Expectations

I want this to be a real, maintainable software project rather than a quick script or a collection of disconnected automations.

Take ownership of understanding the requirements, inspecting the existing repository and available data, proposing the architecture, creating a practical implementation roadmap, and deciding the appropriate development stages.

You should determine the best order of implementation, identify dependencies, define milestones, and maintain project documentation as the project evolves.

Do not assume the structure or format of my bank's CSV. Inspect the actual available data before making data-processing decisions.

Prioritize correctness, privacy, explainability, testability, maintainability, and usefulness over unnecessary complexity.

I want to understand the project as it is built. Explain important design decisions, concepts, trade-offs, and code when appropriate. Do not generate huge amounts of unexplained code.

Build incrementally, verify your work, run tests, and keep the documentation updated. Avoid implementing every future feature immediately. Establish a working foundation and expand it logically.

The final objective is a personal finance system that requires as little manual effort as reasonably possible while giving me an accurate understanding of my financial life.