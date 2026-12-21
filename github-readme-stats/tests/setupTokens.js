// Match production token discovery without depending on developer credentials.
for (const name of Object.keys(process.env)) {
  if (/^PAT_\d+$/.test(name)) {
    delete process.env[name];
  }
}
process.env.PAT_1 = "mock-one";
process.env.PAT_3 = "mock-three";
