# Creator Innovia

**Your ideas, your people, your progress. All in one little journal.**

Creator Innovia is a role-based creative workspace designed to help content creators, team members, and brand collaborators manage their projects, campaigns, tasks, and finances from a single interface.

This repository contains the **frontend implementation** of Creator Innovia. The complete application integrates this interface with a separately maintained FastAPI backend and a MongoDB Atlas database.

## Project objectives

- Provide a centralized workspace for content creation and brand collaborations.
- Simplify task assignment, progress tracking, and team coordination.
- Help creators manage expenses, campaign payments, and profit.
- Present role-specific dashboards with appropriate access permissions.
- Connect creators and collaborators based on their selected creative niche.

## Key features

### Authentication

- Sign In and Create Account screens with role selection.
- Email, password, confirmation, and role-specific form validations.
- Password strength indicator and show/hide password controls.
- Account enrollment through private, single-use invitation codes.
- Backend-managed login sessions and logout.
- Personalized workspace themes for Lifestyle & Aesthetic, Tech & AI, Wellness & Cozy, and Food & Coffee.

### Content Creator Dashboard

- Expense and financial ledger management.
- Campaign overview, collaboration tracking, and payment updates.
- Team membership management and task assignment.
- Monitoring of task completion and recorded working hours.
- Niche-based discovery and connection requests.

### Team Member Dashboard

- Access to assigned tasks and authorized workspace campaigns.
- Content production workflow and task completion updates.
- Focus timer and working-hour logs.
- Financial ledger and campaign payment information excluded from team access.

### Collaborator Dashboard

- Access to assigned brand campaigns.
- Campaign brief and deadline updates.
- Niche-based creator discovery and connection management.
- Restricted access to internal expenses and team tasks.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| UI/UX design | Figma wireframes, responsive layouts, niche-based themes |
| Backend (separate local project) | Python, FastAPI, Pydantic, Uvicorn |
| Database (separate local project) | MongoDB Atlas, PyMongo |
| API communication | JavaScript Fetch API, JSON, HTTP session cookies |
| API testing | Postman, Swagger UI |
| Development tools | VS Code, Git, GitHub |

## System architecture

```mermaid
flowchart LR
    U[Creator / Team Member / Collaborator] --> F[HTML, CSS and JavaScript]
    F <-->|HTTP / JSON| B[FastAPI Backend]
    B <-->|PyMongo| D[(MongoDB Atlas)]
```

The frontend communicates with the backend through API requests. The backend validates data, checks account permissions, and performs database operations. MongoDB credentials are never required in frontend code.

## Repository structure

```text
INNOVIA/
├── frontend/
│   ├── index.html
│   └── src/
│       ├── app.js
│       └── styles.css
└── README.md
```

| File | Purpose |
| --- | --- |
| `frontend/index.html` | Authentication forms, workspace shell, dialogs and page structure |
| `frontend/src/styles.css` | Styling, responsive layouts and creative niche themes |
| `frontend/src/app.js` | Form validations, dashboard rendering, user interactions and API connections |

## Getting started

### Clone the frontend repository

```powershell
git clone https://github.com/riddhi-ai/INNOVIA.git
cd INNOVIA
```

### Run the complete application locally

The frontend repository alone does not include the authentication service, API implementation, or database configuration. Full functionality requires the separate Creator Innovia backend package and a configured MongoDB Atlas connection.

If you already have the complete Creator Innovia project on your computer:

1. Open the full project folder in VS Code.
2. Ensure the backend has its private `backend/.env` configuration, including `MONGO_URI` and `DB_NAME`.
3. Ensure the local Python environment and dependencies are available.
4. From the full project root, run the launcher:

```powershell
.\.venv\Scripts\python.exe launch.py
```

If the environment is not created yet, use the full project's Windows launcher, `START_CREATOR_INNOVIA.cmd`, to complete setup first.

Select the appropriate launcher option:

- **1:** Start the website with existing registered accounts.
- **2:** Create new demo accounts, sample database records, and execute live API checks.
- **3:** Generate private enrollment codes for new account registration.

Open **http://127.0.0.1:8000/workspace/** in the browser and leave the backend terminal running.

The current frontend expects a same-origin local FastAPI server on port 8000. Opening the HTML file directly, using Live Server, or publishing the frontend on GitHub Pages does not enable working authentication or database-backed functionality.

## Backend integration

The following are representative API routes in the separate backend:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Check database connectivity |
| POST | `/auth/register` | Register an account |
| POST | `/auth/login` | Sign in |
| GET | `/auth/me` | Retrieve the current authenticated user |
| POST | `/auth/logout` | End the current session |
| GET / POST | `/auth/expenses` | View and create expenses |
| GET / POST | `/auth/collaborations` | View and create campaigns |
| GET / POST | `/auth/tasks` | View and create tasks |
| GET / POST | `/auth/team/members` | View or add team members |
| GET / POST | `/auth/team/time-logs` | View or record working hours |
| GET | `/auth/matches` | Retrieve niche discovery and connections |

Resource-specific PUT, PATCH, and DELETE operations support updates and removal where permitted by the backend. Not every role can access every route.

The main persistent records include users, expenses, collaborations, tasks, team memberships, time logs, and match requests. Sessions and invitations are also managed by the database. Some interface preferences, such as sticky notes and camera preferences, are stored locally in the browser.

## Testing and evaluation

The full local application provides:

- Database health check: `http://127.0.0.1:8000/health`
- Interactive API documentation: `http://127.0.0.1:8000/docs`
- Website: `http://127.0.0.1:8000/workspace/`

Suggested evaluation workflow:

1. Verify the backend and MongoDB connection.
2. Sign in with each of the three user roles.
3. Test valid and invalid authentication inputs.
4. Create a campaign and an expense as a creator.
5. Assign a task to a team member and update its completion status.
6. Edit an assigned campaign brief as a collaborator.
7. Verify that restricted API operations are denied.
8. Refresh MongoDB Atlas Data Explorer to confirm persistent changes.
9. Test logout and verify that authenticated requests require a new sign-in.

The separate Postman collection and launcher demo tests can be used to verify these operations. Live test results should be recorded when the application is executed against the configured database.

## Development approach

The frontend is organized around the following feature milestones:

1. Requirements analysis and Figma wireframing
2. HTML structure and authentication interface
3. CSS styling and responsive creative themes
4. JavaScript input validation and user interactions
5. Role-based workspace dashboards
6. Backend API and database integration
7. Testing, debugging, and usability improvements

## Security and current scope

Passwords are hashed by the backend using scrypt. The local application uses database-backed sessions, expiring invitation codes, request validation, and server-side authorization checks. MongoDB credentials and other private configuration are excluded from this frontend repository.

This project is a local development application intended for demonstration and evaluation, not a production internet deployment. Production use would require HTTPS, secure-cookie configuration, account recovery and verification features, and further security testing.

---
**Creator Innovia** — A collaborative digital workspace for the creator economy.
