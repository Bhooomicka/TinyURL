# TinyURL

A simple Flask-based URL shortener with QR code generation and RESTful API support.

## Features

- Shorten long URLs to easy-to-share short links
- Generate QR codes for each shortened URL
- RESTful API for programmatic access
- Rate limiting and basic API key authentication
- Stores URLs in a SQLite database
- **Set expiry timer for short URLs**

## Setup

1. **Clone the repository:**
   ```sh
   git clone https://github.com/Bhooomicka/TinyURL.git
   cd TinyURL
   ```

2. **Create and activate a virtual environment:**
   ```sh
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```sh
   pip install -r requirements.txt
   ```

4. **Set the secrets** (the app refuses to start without them):
   ```sh
   export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
   export API_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(16))')"
   ```

5. **Run the app:**
   ```sh
   python app.py
   ```
   The app will be available at [http://localhost:5001](http://localhost:5001).
   Optional environment variables: `PORT` (default 5001), `HOST` (default 127.0.0.1),
   `FLASK_DEBUG=1` to turn on debug mode for local development only.
   To scan QR codes from your phone, start with `HOST=0.0.0.0` and open the app at your computer's
   local IP (e.g. `http://192.168.x.x:5001`), so the generated links use that address.

### Run with Docker

```sh
docker build -t tinyurl .
docker run -p 5001:5001 -e SECRET_KEY="..." -e API_KEY="..." tinyurl
```

## REST API Usage

### Shorten a URL

- **Endpoint:** `POST /api/shorten`
- **Headers:** `x-api-key: <your API_KEY>`
- **Body:**  
  ```json
  { "long_url": "https://www.example.com", "expiry_minutes": 60 }
  ```
  - `expiry_minutes` (optional): Number of minutes before the short URL expires.
- **Response:**  
  ```json
  { "short_url": "http://<your_ip>:5001/abc123", "expires_at": "2025-09-05T12:34:56" }
  ```

### Expand a Short URL

- **Endpoint:** `GET /api/expand/<short_url>`
- **Headers:** `x-api-key: <your API_KEY>`
- **Response:**  
  ```json
  { "long_url": "https://www.example.com", "expires_at": "2025-09-05T12:34:56" }
  ```

## Security Features

- Input validation for URLs
- Rate limiting to prevent abuse
- API key required for API endpoints (compared in constant time)
- Secrets read from environment variables, never stored in the code
- Debug mode off by default
- Basic logging of API requests
- **Short URLs can expire after a set time**

## License

MIT