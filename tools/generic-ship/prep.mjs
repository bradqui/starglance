// The app's generic ship: the model's shape only (the hologram never shows paint), thinned
// and Draco-compressed.
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { dedup, draco, prune, simplify, weld, join, flatten } from "@gltf-transform/functions";
import { MeshoptSimplifier } from "meshoptimizer";
import draco3d from "draco3dgltf";
import fs from "node:fs";
const [, , src, out, ratio] = process.argv;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  "draco3d.decoder": await draco3d.createDecoderModule(),
  "draco3d.encoder": await draco3d.createEncoderModule(),
});
const doc = await io.read(src);
for (const t of doc.getRoot().listTextures()) t.dispose();
for (const m of doc.getRoot().listMaterials()) m.setBaseColorTexture(null).setNormalTexture(null).setMetallicRoughnessTexture(null).setOcclusionTexture(null).setEmissiveTexture(null);
for (const mesh of doc.getRoot().listMeshes())
  for (const p of mesh.listPrimitives()) for (const sem of p.listSemantics()) if (sem !== "POSITION" && sem !== "NORMAL") p.setAttribute(sem, null);
await MeshoptSimplifier.ready;
await doc.transform(flatten(), join(), weld(), simplify({ simplifier: MeshoptSimplifier, ratio: Number(ratio), error: 0.0008 }), dedup(), prune(), draco());
await io.write(out, doc);
let tris = 0;
for (const mesh of doc.getRoot().listMeshes()) for (const p of mesh.listPrimitives()) tris += (p.getIndices()?.getCount() ?? 0) / 3;
console.log(out, fs.statSync(out).size, "bytes,", Math.round(tris), "triangles");
