// This module is fetched only when the player opts in to the model download.
import {CreateMLCEngine} from "./web-llm.js?v=2655840c7eb9";
let engine;
self.onmessage = async ({data}) => {
  try {
    if (data.init) {
      const adapter = await navigator.gpu?.requestAdapter();
      if (!adapter) throw Error("No compatible GPU");
      const precision = adapter.features.has("shader-f16") ? "16" : "32";
      engine = await CreateMLCEngine("Qwen2.5-3B-Instruct-q4f" + precision + "_1-MLC", {
        initProgressCallback: r => postMessage({progress: r.text})
      }, {context_window_size: 2048});
      postMessage({ready:true});
    } else {
      const result = await engine.chat.completions.create({
        messages:data.messages, temperature:0.35, max_tokens:320, seed:data.attempt
      });
      postMessage({text:result.choices[0].message.content});
    }
  } catch { postMessage({failed:true}); }
};
