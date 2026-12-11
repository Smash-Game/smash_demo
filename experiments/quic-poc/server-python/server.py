import asyncio
import logging
from pathlib import Path

from aioquic.asyncio import QuicConnectionProtocol, serve
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import (
    ConnectionTerminated,
    DatagramFrameReceived,
    HandshakeCompleted,
    StreamDataReceived,
)
from aioquic.quic.packet import QuicProtocolVersion


HOST = "127.0.0.1"
PORT = 8766
ALPN = "smash-poc"

BASE_DIR = Path(__file__).resolve().parent
CERT_FILE = BASE_DIR / "certs" / "server.crt"
KEY_FILE = BASE_DIR / "certs" / "server.key"


class SmashQuicProtocol(QuicConnectionProtocol):
    def quic_event_received(self, event):
        if isinstance(event, HandshakeCompleted):
            logging.info(
                "[CONNECTED] QUIC handshake completed | ALPN=%s | "
                "session_resumed=%s",
                event.alpn_protocol,
                event.session_resumed,
            )

        elif isinstance(event, ConnectionTerminated):
            logging.info(
                "[DISCONNECTED] error_code=%s | reason=%s",
                event.error_code,
                event.reason_phrase,
            )

        elif isinstance(event, DatagramFrameReceived):
            received_count = getattr(self, "_datagram_received_count", 0) + 1
            self._datagram_received_count = received_count

            # Echo the exact payload so the client can verify each
            # response by its sequence ID. QUIC DATAGRAM remains unreliable;
            # this response is an application-level test acknowledgment.
            response = event.data

            self._quic.send_datagram_frame(response)
            self.transmit()

            # Avoid per-packet console I/O distorting burst-test results.
            if received_count == 1 or received_count % 100 == 0:
                logging.info(
                    "[DATAGRAM ECHO] count=%d | length=%d",
                    received_count,
                    len(response),
                )

            if received_count <= 5:
                logging.info(
                    "[DATAGRAM RAW] count=%d | hex=%s | data=%r",
                    received_count,
                    event.data.hex(),
                    event.data,
                )

        elif isinstance(event, StreamDataReceived):
            received = event.data.decode("utf-8", errors="replace")

            logging.info(
                "[STREAM RECEIVED] stream_id=%d | data=%r | "
                "length=%d | end_stream=%s",
                event.stream_id,
                received,
                len(event.data),
                event.end_stream,
            )

            # ClientからのFINを受け取ったら、同じStreamで返信する。
            if event.end_stream:
                response = b"Hello from Smash Server"

                self._quic.send_stream_data(
                    event.stream_id,
                    response,
                    end_stream=True,
                )

                self.transmit()

                logging.info(
                    "[STREAM SENT] stream_id=%d | data=%r | "
                    "length=%d | end_stream=True",
                    event.stream_id,
                    response.decode("utf-8"),
                    len(response),
                )


async def main():
    if not CERT_FILE.exists():
        raise FileNotFoundError(f"Certificate not found: {CERT_FILE}")

    if not KEY_FILE.exists():
        raise FileNotFoundError(f"Private key not found: {KEY_FILE}")

    configuration = QuicConfiguration(
        is_client=False,
        alpn_protocols=[ALPN],
        max_datagram_frame_size=65536,
        supported_versions=[QuicProtocolVersion.VERSION_1],
    )

    configuration.load_cert_chain(
        certfile=str(CERT_FILE),
        keyfile=str(KEY_FILE),
    )

    server = await serve(
        HOST,
        PORT,
        configuration=configuration,
        create_protocol=SmashQuicProtocol,
    )

    logging.info("========================================")
    logging.info("SMASH QUIC TEST SERVER")
    logging.info("========================================")
    logging.info("Address : %s:%d", HOST, PORT)
    logging.info("QUIC    : Version 1 only")
    logging.info("TLS     : 1.3 (required by QUIC)")
    logging.info("ALPN    : %s", ALPN)
    logging.info("DATAGRAM: enabled")
    logging.info("========================================")
    logging.info("Waiting for connections... Press Ctrl+C to stop.")

    try:
        await asyncio.Event().wait()
    finally:
        server.close()
        logging.info("Server stopped.")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nShutdown requested.")
