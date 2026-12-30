import {WorkerEntrypoint} from 'cloudflare:workers';
import companion, {accountUsage} from './worker.mjs';

export default class Metrics extends WorkerEntrypoint {
  fetch(request) {
    return companion.fetch(request, this.env);
  }

  // Only Workers with a service binding can call this. No credentials,
  // caller-defined queries or reporting-database reads are needed.
  d1Usage() {
    return accountUsage(this.env, new Date(Date.now()).toISOString());
  }
}
