# Easypanel Deployment Notes

AETHER is structured for independent service deployment in Easypanel:

1. **Database Service**:
   - Image: `pgvector/pgvector:pg16`
   - Persistent Volume: `/var/lib/postgresql/data`

2. **Backend Service**:
   - Build Path: `/backend`
   - Dockerfile: `Dockerfile`
   - Leave the command override empty. The image applies database migrations before starting the API.
   - Port: `8000`
   - Healthcheck: `/api/v1/health`
   - Persistent Volume: `/data/uploads`
   - Persistent Volume: `/data/voice-models`
   - Set the [first administrator](../../docs/DEPLOYMENT.md#first-administrator) in the backend environment before deploying.

3. **Frontend Service**:
   - Build Path: `/frontend`
   - Dockerfile: `Dockerfile`
   - Port: `80`
   - Build Arg: `VITE_API_BASE_URL=https://api.your-domain.com/api/v1`
