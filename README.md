## Running the code

  Run `npm i` to install the dependencies.

  Run `npm run dev` to start the development server.

## AI image review setup

The trained TensorFlow EfficientNet-B0 model is in `inference/models/road_waste_model.keras`. A small FastAPI service loads it, and a Supabase Edge Function securely passes uploaded report photos to that service. The model and its class mapping are included so the inference Docker image can be built from a clean checkout.

### Run the model service locally

From the project root, build and run the inference service with Docker:

```sh
docker build -t civic-image-review ./inference
docker run --rm -p 8000:8000 -e MODEL_API_KEY=replace-with-a-long-random-secret civic-image-review
```

The health endpoint is `http://localhost:8000/health`. The prediction endpoint requires the `X-API-Key` header.

### Connect Supabase and deploy

1. Run `supabase/problem_images.sql` and then `supabase/ai_image_review.sql` in the Supabase SQL Editor.
2. Deploy the Docker service to a host that supports containers. Set `MODEL_API_KEY` there to a long random secret and note the service's public base URL.
3. Set the Supabase Edge Function secrets to the deployed service URL and the same secret: `supabase secrets set MODEL_API_URL=https://your-model-service.example MODEL_API_KEY=your-long-random-secret`.
4. Deploy the proxy: `supabase functions deploy verify-problem-image`.

The model recognizes **Broken Road**, **Plastic Bottle**, **paper**, and **trash**. Road reports are checked for Broken Road; Garbage reports are checked against the three waste classes. Other report categories, low-confidence predictions, and service failures go to manual review or remain unchecked. A classifier always chooses among its known classes, so the confidence threshold reduces false approvals but cannot reliably detect every kind of unrelated image. Reports continue through the existing admin status workflow.

