import net from "node:net";

const ports = [3000, 8000];

for (const port of ports) {
  net.createServer((client) => {
    const upstream = net.connect(port, "host.docker.internal");
    client.pipe(upstream).pipe(client);
    client.on("error", () => upstream.destroy());
    upstream.on("error", () => client.destroy());
  }).listen(port, "127.0.0.1");
}

console.log(`Forwarding container localhost ports: ${ports.join(", ")}`);
