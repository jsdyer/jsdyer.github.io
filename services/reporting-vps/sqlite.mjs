// In-process binding for trusted SQL from the existing CoolCode Workers.
// The caller owns the DatabaseSync connection and serializes outer transactions.
// No SQL or credentials cross a network boundary here.
function value(input) {
  if (input === null || typeof input === 'string' || input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (typeof input === 'boolean') return Number(input);
  if (typeof input === 'number' && Number.isFinite(input)) {
    if (!Number.isInteger(input)) return input;
    if (Number.isSafeInteger(input)) return BigInt(input);
  }
  throw new TypeError('Unsupported SQLite parameter');
}

export function d1(database) {
  const statements = new WeakMap();
  function execute(statement, mode, option) {
    const bound = statements.get(statement);
    if (!bound) throw new TypeError('Statement belongs to a different binding');
    // Compile only at execution. A previous statement in this same batch
    // may have created the table or view referenced by this one.
    const sql = database.prepare(bound.query);
    try {
      if (mode === 'first') {
        const row = sql.get(...bound.args);
        if (!row) return null;
        if (option === undefined) return {...row};
        if (!Object.hasOwn(row, option)) throw new Error('Missing result column');
        return row[option];
      }
      if (mode === 'raw') {
        sql.setReturnArrays(true);
        const rows = sql.all(...bound.args);
        if (option?.columnNames) rows.unshift(sql.columns().map(column => column.name));
        return rows;
      }
      // Drain RETURNING too. The Worker uses the result of conditional
      // inserts and updates to decide which other work is eligible.
      const results = sql.all(...bound.args).map(row => ({...row}));
      return {success: true, results};
    } finally {
      sql.close?.();
    }
  }

  function prepare(query, args = []) {
    const statement = {
      bind(...params) { return prepare(query, params.map(value)); },
      async all() { return execute(statement, 'all'); },
      async run() { return execute(statement, 'run'); },
      async first(column) { return execute(statement, 'first', column); },
      async raw(options) { return execute(statement, 'raw', options); }
    };
    statements.set(statement, {query, args});
    return statement;
  }

  return {
    prepare(query) { return prepare(query); },
    async batch(items) {
      // A savepoint also works within an outer receipt + counter transaction.
      // Keep the entire batch synchronous until release, including error paths.
      database.exec('SAVEPOINT cc_worker_batch');
      try {
        const results = items.map(item => execute(item, 'all'));
        database.exec('RELEASE cc_worker_batch');
        return results;
      } catch (error) {
        // SQLite can roll back the entire transaction on an I/O failure.
        // A second rollback would hide the original failure and its code.
        if (database.isTransaction) database.exec('ROLLBACK TO cc_worker_batch; RELEASE cc_worker_batch');
        throw error;
      }
    }
  };
}
