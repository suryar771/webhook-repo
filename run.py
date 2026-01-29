from dotenv import load_dotenv

from app import create_app


load_dotenv()
app = create_app()


if __name__ == "__main__":
    # Flask dev server (not for production).
    app.run(host="0.0.0.0", port=5001, debug=True)

