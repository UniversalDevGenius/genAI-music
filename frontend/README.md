# Frontend: Next.js web client

This directory contains a very simple user interface for the AI music generator.  It is built with [Next.js](https://nextjs.org/) and communicates with the backend via REST.  The UI collects a user ID, a prompt, an optional duration and BPM, and then displays the generated audio in a player.

## Getting started

Install dependencies and run the development server:

```bash
cd frontend
npm install
npm run dev
```

This starts the app on [http://localhost:3000](http://localhost:3000).  The page expects the backend API to be running on [http://localhost:8000](http://localhost:8000).  You can change the API base URL by setting the `NEXT_PUBLIC_API_URL` environment variable before running the dev server:

```bash
NEXT_PUBLIC_API_URL=https://api.example.com npm run dev
```

Build for production and start the server:

```bash
npm run build
npm start
```

## Docker

The provided `Dockerfile` builds and serves the Next.js application.  It performs a production build and then runs `next start`.  The API base URL can be overridden at runtime with `NEXT_PUBLIC_API_URL`.

Example:

```bash
docker build -t ai-music-frontend .
docker run -p 3000:3000 -e NEXT_PUBLIC_API_URL="http://backend:8000" ai-music-frontend
```

## Notes

- This UI does not include authentication or persistent user sessions.  The `user_id` field must be manually filled in for each request.  In a production environment you should implement a proper authentication flow and store the user ID in a cookie or token.
- The styling is deliberately minimal to focus on functionality.  Feel free to replace the inline styles with a CSS framework such as Tailwind or your own styles.