FROM node:24-bookworm-slim
WORKDIR /app
RUN node --input-type=module -e "import {DatabaseSync} from 'node:sqlite'; if (!DatabaseSync.prototype.setAuthorizer) throw Error('Update the node:24-bookworm-slim image')"
COPY server.mjs store.mjs sqlite.mjs public.mjs visitor.mjs preview.mjs ./
RUN node --check visitor.mjs && node --check preview.mjs && node --check server.mjs && node --check public.mjs
USER node
CMD ["node", "server.mjs"]
