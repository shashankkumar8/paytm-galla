export interface MerkleStep {
  position: "left" | "right";
  hash: string;
}

async function sha256Hex(text: string): Promise<string> {
  const bytes = new TextEncoder().encode(text);
  const digest = await window.crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export async function verifyMerkleProofOffline(
  leafHash: string,
  proofPath: MerkleStep[],
  expectedRoot: string
): Promise<{ valid: boolean; computedRoot: string }> {
  let curr = leafHash.trim().toLowerCase();
  for (const step of proofPath) {
    const sib = step.hash.trim().toLowerCase();
    curr = step.position === "left"
      ? await sha256Hex(`NODE|${sib}|${curr}`)
      : await sha256Hex(`NODE|${curr}|${sib}`);
  }
  return { valid: curr === expectedRoot.trim().toLowerCase(), computedRoot: curr };
}
