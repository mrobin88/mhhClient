# Career Climb

A typing and job skills game for any client, with scores saved to their client record.

1. Staff open a client in the staff app and press **Make a game PIN**.
2. The client goes to `/climb` and signs in with their phone number and that PIN.
3. Scores save by themselves and show up on the client's page.

- `careerclimb/`: game accounts, sessions and the API. It has its own tables and changes none of the existing ones.
- `frontend/public/climb/`: the game, plain HTML and JavaScript with no build step. Only `js/account.js` and `index.html` (sign in) know about this app. The rest is copied from the Career Climb project.
- `frontend/src/staff/components/ClientCareerClimb.vue`: the box on the client page.

A game login cannot open staff, client or Pit Stop pages. Clients should play on a computer where no staff member is signed in, because the staff app keeps its own sign-in.

Before going live: the production API address is written in `js/account.js`, the same one the frontend build uses.
