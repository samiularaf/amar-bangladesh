import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {
  status,
  headers: { ...corsHeaders, "Content-Type": "application/json" },
});

Deno.serve(async (request) => {
  if (request.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (request.method !== "POST") return json({ error: "Method not allowed" }, 405);

  const authorization = request.headers.get("Authorization");
  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY");
  const modelApiUrl = Deno.env.get("MODEL_API_URL");
  const modelApiKey = Deno.env.get("MODEL_API_KEY");
  if (!authorization || !supabaseUrl || !anonKey || !modelApiUrl || !modelApiKey) return json({ error: "Model review service is not configured" }, 503);

  const supabase = createClient(supabaseUrl, anonKey, { global: { headers: { Authorization: authorization } } });
  const { data: { user }, error: authError } = await supabase.auth.getUser();
  if (authError || !user) return json({ error: "Unauthorized" }, 401);

  try {
    const { imagePath, category } = await request.json();
    if (typeof imagePath !== "string" || !imagePath.startsWith(`${user.id}/`)) return json({ error: "Invalid image path" }, 400);
    const { data: image, error: imageError } = await supabase.storage.from("problem-images").download(imagePath);
    if (imageError || !image) return json({ error: "Could not read uploaded image" }, 400);
    if (!new Set(["image/jpeg", "image/png", "image/webp"]).has(image.type)) return json({ error: "Unsupported image type" }, 400);

    const bytes = new Uint8Array(await image.arrayBuffer());
    let binary = "";
    for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    const response = await fetch(`${modelApiUrl.replace(/\/$/, "")}/predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": modelApiKey },
      body: JSON.stringify({ category, image_base64: btoa(binary) }),
      signal: AbortSignal.timeout(90000),
    });
    if (!response.ok) return json({ error: "Model inference unavailable" }, 502);
    const result = await response.json();
    const status = ["verified", "not_relevant", "needs_review"].includes(result.status) ? result.status : "needs_review";
    return json({ status, reason: String(result.reason || "").slice(0, 500), confidence: Math.max(0, Math.min(1, Number(result.confidence) || 0)) });
  } catch {
    return json({ error: "Image review failed" }, 502);
  }
});
