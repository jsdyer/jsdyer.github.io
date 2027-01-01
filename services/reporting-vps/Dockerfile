FROM node:24-bookworm-slim
WORKDIR /app
# Docker's root filesystem is read-only. Large SQLite savepoint journals
# need writable scratch space on the receiver's private data mount.
ENV SQLITE_TMPDIR=/data
RUN node --input-type=module -e "import {DatabaseSync} from 'node:sqlite'; if (!DatabaseSync.prototype.setAuthorizer) throw Error('Update the node:24-bookworm-slim image')"
COPY server.mjs store.mjs sqlite.mjs overview.mjs public.mjs traffic.mjs visitor.mjs preview.mjs ./
RUN node --check visitor.mjs && node --check preview.mjs && node --check server.mjs && node --check public.mjs && node --check traffic.mjs
USER node
CMD ["node", "server.mjs"]
