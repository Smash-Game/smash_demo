
using System;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using Microsoft.Quic;
using System.Collections.Concurrent;

internal static unsafe class Program
{
    private const ushort Port = 8766;
    private const string Host = "127.0.0.1";
    private const string AlpnName = "smash-poc";
    private const int PendingStatus = 0x000703E5;

    private static QUIC_API_TABLE* ApiTable;
    private static QUIC_HANDLE* StreamHandle;

    private static QUIC_HANDLE* ConnectionHandle;

    private static readonly ManualResetEventSlim ConnectionConnected = new(false);
    private static readonly ManualResetEventSlim ConnectionShutdownComplete = new(false);

    private static readonly ManualResetEventSlim StreamStartCompleted = new(false);
    private static readonly ManualResetEventSlim StreamSendCompleted = new(false);
    private static readonly ManualResetEventSlim StreamShutdownComplete = new(false);

    private static string? NegotiatedAlpn;
    private static int StreamStartStatus;
    private static int StreamSendCanceled;

    private static readonly ManualResetEventSlim StreamPeerFinReceived = new(false);

    private static readonly StringBuilder StreamReceivedText = new();

    private static readonly ManualResetEventSlim DatagramSendEnabled =
    new(false);

    private static readonly ManualResetEventSlim DatagramReceived =
        new(false);

    private static int DatagramSendEnabledFlag;
    private static int DatagramMaxSendLength;
    private static string? DatagramReceivedText;

    private static readonly ConcurrentDictionary<IntPtr, byte>
        PendingDatagramSends = new();

    private static int Main()
    {
        QUIC_HANDLE* registration = null;
        QUIC_HANDLE* configuration = null;
        QUIC_HANDLE* connection = null;

        IntPtr appNameMemory = IntPtr.Zero;
        IntPtr serverNameMemory = IntPtr.Zero;

        try
        {
            // 1. MsQuic API initialization
            ApiTable = MsQuic.Open();
            Console.WriteLine("[OK] MsQuic API initialized.");

            // 2. Registration
            appNameMemory = Marshal.StringToCoTaskMemUTF8("Smash.Quic.Poc");

            QUIC_REGISTRATION_CONFIG registrationConfig = new()
            {
                AppName = (sbyte*)appNameMemory,
                ExecutionProfile = QUIC_EXECUTION_PROFILE.LOW_LATENCY
            };

            int status = ApiTable->RegistrationOpen(
                &registrationConfig,
                &registration
            );

            CheckStatus(status, "RegistrationOpen");
            Console.WriteLine("[OK] Registration opened.");

            // 3. ALPN
            byte* alpnBytes = stackalloc byte[]
            {
                (byte)'s', (byte)'m', (byte)'a',
                (byte)'s', (byte)'h', (byte)'-',
                (byte)'p', (byte)'o', (byte)'c'
            };

            QUIC_BUFFER alpn = new()
            {
                Length = (uint)AlpnName.Length,
                Buffer = alpnBytes
            };

            QUIC_SETTINGS settings = default;

            settings.DatagramReceiveEnabled = 1;
            settings.IsSet.DatagramReceiveEnabled = 1;

            Console.WriteLine("[INFO] QUIC DATAGRAM receive enabled in settings.");

            // 4. Configuration
            status = ApiTable->ConfigurationOpen(
                registration,
                &alpn,
                1,
                &settings,
                (uint)sizeof(QUIC_SETTINGS),
                null,
                &configuration
            );

            CheckStatus(status, "ConfigurationOpen");
            Console.WriteLine("[OK] Configuration opened.");

            // 5. Client TLS credentials
            // Certificate validation remains enabled.
            QUIC_CREDENTIAL_CONFIG credential = new()
            {
                Type = QUIC_CREDENTIAL_TYPE.NONE,
                Flags = QUIC_CREDENTIAL_FLAGS.CLIENT
            };

            status = ApiTable->ConfigurationLoadCredential(
                configuration,
                &credential
            );

            CheckStatus(status, "ConfigurationLoadCredential");
            Console.WriteLine("[OK] Client credentials configured.");

            // 6. Connection
            status = ApiTable->ConnectionOpen(
                registration,
                &ConnectionCallback,
                null,
                &connection
            );

            ConnectionHandle = connection;

            CheckStatus(status, "ConnectionOpen");
            Console.WriteLine("[OK] Connection opened.");

            // 7. Start connection
            serverNameMemory = Marshal.StringToCoTaskMemUTF8(Host);

            status = ApiTable->ConnectionStart(
                connection,
                configuration,
                (ushort)MsQuic.QUIC_ADDRESS_FAMILY_INET,
                (sbyte*)serverNameMemory,
                Port
            );

            CheckPendingOrSuccess(status, "ConnectionStart");

            if (status == PendingStatus)
            {
                Console.WriteLine("[INFO] ConnectionStart returned PENDING.");
            }

            Console.WriteLine();
            Console.WriteLine("======================================");
            Console.WriteLine(" Smash QUIC Client");
            Console.WriteLine("======================================");
            Console.WriteLine($" Server  : {Host}:{Port}");
            Console.WriteLine($" ALPN    : {AlpnName}");
            Console.WriteLine(" Status  : CONNECTING");
            Console.WriteLine("======================================");

            // 8. Wait for connection
            int waitResult = WaitHandle.WaitAny(
                new[]
                {
                    ConnectionConnected.WaitHandle,
                    ConnectionShutdownComplete.WaitHandle
                },
                15000
            );

            if (waitResult == WaitHandle.WaitTimeout)
            {
                throw new TimeoutException(
                    "QUIC connection timed out after 15 seconds."
                );
            }

            if (waitResult == 1)
            {
                throw new InvalidOperationException(
                    "QUIC connection terminated before CONNECTED."
                );
            }

            Console.WriteLine("[OK] QUIC connection established.");

            // 9. Verify ALPN
            Console.WriteLine($"[INFO] Negotiated ALPN: {NegotiatedAlpn}");

            if (NegotiatedAlpn != AlpnName)
            {
                throw new InvalidOperationException(
                    $"ALPN mismatch. Expected={AlpnName}, Actual={NegotiatedAlpn}"
                );
            }

            Console.WriteLine("[OK] ALPN verified.");

            // 10. Verify TLS handshake information
            QUIC_HANDSHAKE_INFO handshakeInfo = default;
            uint handshakeInfoLength = (uint)sizeof(QUIC_HANDSHAKE_INFO);

            status = ApiTable->GetParam(
                connection,
                MsQuic.QUIC_PARAM_TLS_HANDSHAKE_INFO,
                &handshakeInfoLength,
                &handshakeInfo
            );

            CheckStatus(status, "GetParam(TLS_HANDSHAKE_INFO)");

            Console.WriteLine();
            Console.WriteLine("======================================");
            Console.WriteLine(" TLS Handshake Information");
            Console.WriteLine("======================================");
            Console.WriteLine($" Protocol     : {handshakeInfo.TlsProtocolVersion}");
            Console.WriteLine($" Cipher       : {handshakeInfo.CipherAlgorithm}");
            Console.WriteLine($" Cipher Suite : {handshakeInfo.CipherSuite}");
            Console.WriteLine($" Key Exchange : {handshakeInfo.KeyExchangeAlgorithm}");

            if (handshakeInfo.TlsProtocolVersion != QUIC_TLS_PROTOCOL_VERSION.TLS_1_3)
            {
                throw new InvalidOperationException(
                    "TLS 1.3 was not negotiated."
                );
            }

            Console.WriteLine("[OK] TLS 1.3 verified.");

            // 11. Open a bidirectional stream
            QUIC_HANDLE* stream = null;

            status = ApiTable->StreamOpen(
                connection,
                QUIC_STREAM_OPEN_FLAGS.NONE,
                &StreamCallback,
                null,
                &stream
            );

            CheckStatus(status, "StreamOpen");

            StreamHandle = stream;

            Console.WriteLine("[OK] Bidirectional stream opened.");

            // 12. Start stream
            status = ApiTable->StreamStart(
                StreamHandle,
                QUIC_STREAM_START_FLAGS.IMMEDIATE
            );

            CheckPendingOrSuccess(status, "StreamStart");

            Console.WriteLine("[INFO] Waiting for STREAM START_COMPLETE...");

            if (!StreamStartCompleted.Wait(TimeSpan.FromSeconds(10)))
            {
                throw new TimeoutException(
                    "Stream start timed out."
                );
            }

            CheckStatus(StreamStartStatus, "Stream START_COMPLETE");

            Console.WriteLine("[OK] Stream started.");

            // 13. Send data and FIN
            string message = "Hello from Smash Client";
            byte[] payload = Encoding.UTF8.GetBytes(message);

            Console.WriteLine();
            Console.WriteLine($"[SEND] {message}");

            SendStreamData(payload);

            // 14. Wait for SEND_COMPLETE
            if (!StreamSendCompleted.Wait(TimeSpan.FromSeconds(15)))
            {
                throw new TimeoutException(
                    "Stream send completion timed out."
                );
            }

            if (Volatile.Read(ref StreamSendCanceled) != 0)
            {
                throw new InvalidOperationException(
                    "Stream send was canceled."
                );
            }

            Console.WriteLine("[OK] Stream send completed.");
            Console.WriteLine("[OK] FIN sent.");

            // 15. Wait for server response and peer FIN
            Console.WriteLine();
            Console.WriteLine("[INFO] Waiting for server response...");

            if (!StreamPeerFinReceived.Wait(TimeSpan.FromSeconds(15)))
            {
                throw new TimeoutException(
                    "Server response or peer FIN timed out."
                );
            }

            string serverResponse = StreamReceivedText.ToString();

            Console.WriteLine();
            Console.WriteLine($"[INFO] Server response: {serverResponse}");

            if (serverResponse != "Hello from Smash Server")
            {
                throw new InvalidOperationException(
                    $"Unexpected server response: {serverResponse}"
                );
            }

            Console.WriteLine("[OK] Server response verified.");
            Console.WriteLine("[OK] Peer FIN received.");

            Console.WriteLine();
            Console.WriteLine("[SUCCESS] QUIC Bidirectional Stream test passed.");

            // 16. Wait for DATAGRAM send availability
            Console.WriteLine();
            Console.WriteLine("[INFO] Waiting for DATAGRAM send availability...");

            if (!DatagramSendEnabled.Wait(TimeSpan.FromSeconds(10)))
            {
                throw new TimeoutException(
                    "DATAGRAM sending did not become available."
                );
            }

            Console.WriteLine(
                $"[OK] DATAGRAM sending enabled. " +
                $"MaxSendLength={DatagramMaxSendLength}"
            );

            // 17. Send DATAGRAM
            string datagramMessage = "Hello from Smash Client";
            byte[] datagramPayload =
                Encoding.UTF8.GetBytes(datagramMessage);

            Console.WriteLine($"[DATAGRAM SEND] {datagramMessage}");

            SendDatagram(datagramPayload);

            Console.WriteLine("[OK] DATAGRAM submitted.");

            // 18. Wait for server DATAGRAM response
            Console.WriteLine("[INFO] Waiting for DATAGRAM response...");

            if (!DatagramReceived.Wait(TimeSpan.FromSeconds(10)))
            {
                throw new TimeoutException(
                    "DATAGRAM response timed out."
                );
            }

            Console.WriteLine(
                $"[INFO] DATAGRAM response: {DatagramReceivedText}"
            );

            if (DatagramReceivedText != "Hello from Smash Server")
            {
                throw new InvalidOperationException(
                    $"Unexpected DATAGRAM response: {DatagramReceivedText}"
                );
            }

            Console.WriteLine("[OK] DATAGRAM response verified.");
            Console.WriteLine();
            Console.WriteLine("[SUCCESS] QUIC DATAGRAM test passed.");

            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine();
            Console.Error.WriteLine("[ERROR] QUIC client test failed.");
            Console.Error.WriteLine(exception);
            return 1;
        }
        finally
        {
            // 15. Shutdown connection
            if (connection != null)
            {
                if (!ConnectionShutdownComplete.IsSet)
                {
                    ApiTable->ConnectionShutdown(
                        connection,
                        (QUIC_CONNECTION_SHUTDOWN_FLAGS)0,
                        0
                    );

                    if (!ConnectionShutdownComplete.Wait(
                        TimeSpan.FromSeconds(10)))
                    {
                        Console.Error.WriteLine(
                            "[WARN] Connection shutdown timeout."
                        );
                    }
                }
            }

            // 16. Close stream after SHUTDOWN_COMPLETE
            if (StreamHandle != null)
            {
                if (!StreamShutdownComplete.IsSet)
                {
                    StreamShutdownComplete.Wait(
                        TimeSpan.FromSeconds(5)
                    );
                }

                if (StreamShutdownComplete.IsSet)
                {
                    ApiTable->StreamClose(StreamHandle);
                    StreamHandle = null;
                    Console.WriteLine("[OK] Stream closed.");
                }
                else
                {
                    Console.Error.WriteLine(
                        "[WARN] Stream handle was not closed because SHUTDOWN_COMPLETE was not received."
                    );
                }
            }

            // 17. Close connection
            bool safeToClose =
                connection == null ||
                (ConnectionShutdownComplete.IsSet &&
                 StreamHandle == null);

            if (connection != null && safeToClose)
            {
                ApiTable->ConnectionClose(connection);
                Console.WriteLine("[OK] Connection closed.");
            }

            // 18. Close configuration, registration and API
            if (safeToClose)
            {
                if (configuration != null)
                {
                    ApiTable->ConfigurationClose(configuration);
                    Console.WriteLine("[OK] Configuration closed.");
                }

                if (registration != null)
                {
                    ApiTable->RegistrationClose(registration);
                    Console.WriteLine("[OK] Registration closed.");
                }

                if (ApiTable != null)
                {
                    MsQuic.Close(ApiTable);
                    ApiTable = null;
                    Console.WriteLine("[OK] MsQuic API closed.");
                }

                ConnectionHandle = null;
            }
            else
            {
                Console.Error.WriteLine(
                    "[WARN] Native handles retained because shutdown did not complete safely."
                );
            }

            if (appNameMemory != IntPtr.Zero)
            {
                Marshal.FreeCoTaskMem(appNameMemory);
            }

            if (serverNameMemory != IntPtr.Zero)
            {
                Marshal.FreeCoTaskMem(serverNameMemory);
            }
        }
    }

    private static void SendStreamData(byte[] payload)
    {
        if (StreamHandle == null || ApiTable == null)
        {
            throw new InvalidOperationException(
                "Stream is not available."
            );
        }

        // Keep both QUIC_BUFFER and payload memory alive until SEND_COMPLETE.
        int allocationSize = sizeof(QUIC_BUFFER) + payload.Length;
        IntPtr allocation = Marshal.AllocHGlobal(allocationSize);

        try
        {
            QUIC_BUFFER* buffer = (QUIC_BUFFER*)allocation;
            byte* payloadPointer =
                (byte*)allocation + sizeof(QUIC_BUFFER);

            buffer->Length = (uint)payload.Length;
            buffer->Buffer = payloadPointer;

            fixed (byte* source = payload)
            {
                Buffer.MemoryCopy(
                    source,
                    payloadPointer,
                    payload.Length,
                    payload.Length
                );
            }

            int status = ApiTable->StreamSend(
                StreamHandle,
                buffer,
                1,
                QUIC_SEND_FLAGS.FIN,
                (void*)allocation
            );

            CheckPendingOrSuccess(status, "StreamSend");

            // Ownership transfers to SEND_COMPLETE callback.
            allocation = IntPtr.Zero;
        }
        finally
        {
            // Free only if StreamSend did not accept the buffer.
            if (allocation != IntPtr.Zero)
            {
                Marshal.FreeHGlobal(allocation);
            }
        }
    }

    private static void SendDatagram(byte[] payload)
    {
        if (ApiTable == null || ConnectionHandle == null)
        {
            throw new InvalidOperationException(
                "QUIC connection is not available."
            );
        }

        if (Volatile.Read(ref DatagramSendEnabledFlag) == 0)
        {
            throw new InvalidOperationException(
                "QUIC DATAGRAM sending is not enabled."
            );
        }

        int maxSendLength = Volatile.Read(
            ref DatagramMaxSendLength
        );

        if (payload.Length > maxSendLength)
        {
            throw new InvalidOperationException(
                $"DATAGRAM is too large. Payload={payload.Length}, Max={maxSendLength}"
            );
        }

        int allocationSize = sizeof(QUIC_BUFFER) + payload.Length;

        IntPtr allocation = Marshal.AllocHGlobal(allocationSize);

        try
        {
            QUIC_BUFFER* buffer = (QUIC_BUFFER*)allocation;

            byte* payloadPointer =
                (byte*)allocation + sizeof(QUIC_BUFFER);

            buffer->Length = (uint)payload.Length;
            buffer->Buffer = payloadPointer;

            fixed (byte* source = payload)
            {
                Buffer.MemoryCopy(
                    source,
                    payloadPointer,
                    payload.Length,
                    payload.Length
                );
            }

            if (!PendingDatagramSends.TryAdd(allocation, 0))
            {
                throw new InvalidOperationException(
                    "Failed to register DATAGRAM send buffer."
                );
            }

            int status = ApiTable->DatagramSend(
                ConnectionHandle,
                buffer,
                1,
                QUIC_SEND_FLAGS.NONE,
                (void*)allocation
            );

            CheckPendingOrSuccess(status, "DatagramSend");

            // 所有権はDATAGRAM_SEND_STATE_CHANGED callbackへ移る。
            allocation = IntPtr.Zero;
        }
        finally
        {
            // DatagramSendが失敗した場合は呼び出し元で解放する。
            if (allocation != IntPtr.Zero)
            {
                ReleaseDatagramSendBuffer(allocation);
            }
        }
    }

    private static void ReleaseDatagramSendBuffer(
        IntPtr allocation
    )
    {
        if (allocation == IntPtr.Zero)
        {
            return;
        }

        if (PendingDatagramSends.TryRemove(
            allocation,
            out _
        ))
        {
            Marshal.FreeHGlobal(allocation);
        }
    }

    private static void ReleaseAllPendingDatagramSends()
    {
        foreach (IntPtr allocation in PendingDatagramSends.Keys)
        {
            ReleaseDatagramSendBuffer(allocation);
        }
    }

    private static void CheckStatus(int status, string operation)
    {
        if (status != 0)
        {
            throw new InvalidOperationException(
                $"{operation} failed: 0x{unchecked((uint)status):X8}"
            );
        }
    }

    private static void CheckPendingOrSuccess(
        int status,
        string operation
    )
    {
        if (status != 0 && status != PendingStatus)
        {
            CheckStatus(status, operation);
        }
    }

    [UnmanagedCallersOnly(CallConvs = new[] { typeof(CallConvCdecl) })]
    private static int ConnectionCallback(
        QUIC_HANDLE* connection,
        void* context,
        QUIC_CONNECTION_EVENT* connectionEvent
    )
    {
        switch (connectionEvent->Type)
        {
            case QUIC_CONNECTION_EVENT_TYPE.CONNECTED:
            {
                var connected = connectionEvent->CONNECTED;

                NegotiatedAlpn = Encoding.UTF8.GetString(
                    new ReadOnlySpan<byte>(
                        connected.NegotiatedAlpn,
                        connected.NegotiatedAlpnLength
                    )
                );

                Console.WriteLine("[EVENT] CONNECTED");
                ConnectionConnected.Set();
                break;
            }

            case QUIC_CONNECTION_EVENT_TYPE.SHUTDOWN_INITIATED_BY_TRANSPORT:
            {
                var shutdown =
                    connectionEvent->SHUTDOWN_INITIATED_BY_TRANSPORT;

                Console.Error.WriteLine(
                    "[EVENT] SHUTDOWN_INITIATED_BY_TRANSPORT"
                );

                Console.Error.WriteLine(
                    $"        Status    : 0x{unchecked((uint)shutdown.Status):X8}"
                );

                Console.Error.WriteLine(
                    $"        ErrorCode : 0x{shutdown.ErrorCode:X}"
                );

                break;
            }

            case QUIC_CONNECTION_EVENT_TYPE.SHUTDOWN_INITIATED_BY_PEER:
                Console.WriteLine(
                    "[EVENT] SHUTDOWN_INITIATED_BY_PEER"
                );
                break;

            case QUIC_CONNECTION_EVENT_TYPE.SHUTDOWN_COMPLETE:
                Console.WriteLine("[EVENT] SHUTDOWN_COMPLETE");

                // 接続終了後は新しい送信状態通知が来ないため、
                // 残っている送信バッファを回収する。
                ReleaseAllPendingDatagramSends();

                ConnectionShutdownComplete.Set();
                break;

            case QUIC_CONNECTION_EVENT_TYPE.DATAGRAM_STATE_CHANGED:
            {
                var datagramState =
                    connectionEvent->DATAGRAM_STATE_CHANGED;

                Volatile.Write(
                    ref DatagramSendEnabledFlag,
                    datagramState.SendEnabled != 0 ? 1 : 0
                );

                Volatile.Write(
                    ref DatagramMaxSendLength,
                    datagramState.MaxSendLength
                );

                Console.WriteLine(
                    $"[EVENT] DATAGRAM_STATE_CHANGED | " +
                    $"SendEnabled={datagramState.SendEnabled} | " +
                    $"MaxSendLength={datagramState.MaxSendLength}"
                );

                if (datagramState.SendEnabled != 0)
                {
                    DatagramSendEnabled.Set();
                }

                break;
            }

            case QUIC_CONNECTION_EVENT_TYPE.DATAGRAM_SEND_STATE_CHANGED:
            {
                QUIC_DATAGRAM_SEND_STATE sendState =
                    connectionEvent->DATAGRAM_SEND_STATE_CHANGED.State;

                IntPtr clientContext =
                    (IntPtr)connectionEvent
                        ->DATAGRAM_SEND_STATE_CHANGED.ClientContext;

                Console.WriteLine(
                    $"[EVENT] DATAGRAM_SEND_STATE_CHANGED | State={sendState}"
                );

                if (clientContext != IntPtr.Zero)
                {
                    switch (sendState)
                    {
                        case QUIC_DATAGRAM_SEND_STATE.SENT:
                        case QUIC_DATAGRAM_SEND_STATE.LOST_DISCARDED:
                        case QUIC_DATAGRAM_SEND_STATE.ACKNOWLEDGED:
                        case QUIC_DATAGRAM_SEND_STATE.ACKNOWLEDGED_SPURIOUS:
                        case QUIC_DATAGRAM_SEND_STATE.CANCELED:
                        {
                            // ClientContextはinoutなので、
                            // 解放後に後続イベントへ古いポインタを渡さない。
                            connectionEvent
                                ->DATAGRAM_SEND_STATE_CHANGED.ClientContext = null;

                            ReleaseDatagramSendBuffer(clientContext);

                            Console.WriteLine(
                                "[OK] DATAGRAM send buffer released."
                            );

                            break;
                        }

                        case QUIC_DATAGRAM_SEND_STATE.LOST_SUSPECT:
                            // まだ送信状態を追跡するため解放しない。
                            Console.WriteLine(
                                "[INFO] DATAGRAM send suspected lost."
                            );
                            break;
                    }
                }

                break;
            }

            case QUIC_CONNECTION_EVENT_TYPE.DATAGRAM_RECEIVED:
            {
                var datagram = connectionEvent->DATAGRAM_RECEIVED;
                QUIC_BUFFER* buffer = datagram.Buffer;

                if (buffer != null)
                {
                    byte[] receivedBytes = new byte[buffer->Length];

                    Marshal.Copy(
                        (IntPtr)buffer->Buffer,
                        receivedBytes,
                        0,
                        receivedBytes.Length
                    );

                    DatagramReceivedText =
                        Encoding.UTF8.GetString(receivedBytes);

                    Console.WriteLine(
                        $"[DATAGRAM RECEIVED] {DatagramReceivedText} " +
                        $"| Length={receivedBytes.Length}"
                    );

                    DatagramReceived.Set();
                }

                break;
            }
        }

        return 0;
    }

    [UnmanagedCallersOnly(CallConvs = new[] { typeof(CallConvCdecl) })]
    private static int StreamCallback(
        QUIC_HANDLE* stream,
        void* context,
        QUIC_STREAM_EVENT* streamEvent
    )
    {
        switch (streamEvent->Type)
        {
            case QUIC_STREAM_EVENT_TYPE.START_COMPLETE:
            {
                var start = streamEvent->START_COMPLETE;

                StreamStartStatus = start.Status;

                Console.WriteLine(
                    $"[EVENT] STREAM START_COMPLETE | ID={start.ID} | Status=0x{unchecked((uint)start.Status):X8}"
                );

                StreamStartCompleted.Set();
                break;
            }

            case QUIC_STREAM_EVENT_TYPE.RECEIVE:
            {
                var receive = streamEvent->RECEIVE;

                for (uint i = 0; i < receive.BufferCount; i++)
                {
                    QUIC_BUFFER* buffer = &receive.Buffers[i];

                    string received = Encoding.UTF8.GetString(
                        new ReadOnlySpan<byte>(
                            buffer->Buffer,
                            checked((int)buffer->Length)
                        )
                    );

                    StreamReceivedText.Append(received);

                    Console.WriteLine($"[RECEIVE] {received}");
                }

                // Notify MsQuic that the received bytes have been consumed.
                if (receive.TotalBufferLength > 0)
                {
                    ApiTable->StreamReceiveComplete(
                        stream,
                        receive.TotalBufferLength
                    );
                }

                if ((receive.Flags & QUIC_RECEIVE_FLAGS.FIN) != 0)
                {
                    Console.WriteLine("[EVENT] PEER FIN received.");
                    StreamPeerFinReceived.Set();
                }

                break;
            }

            case QUIC_STREAM_EVENT_TYPE.SEND_COMPLETE:
            {
                var send = streamEvent->SEND_COMPLETE;

                if (send.ClientContext != null)
                {
                    Marshal.FreeHGlobal(
                        (IntPtr)send.ClientContext
                    );
                }

                if (send.Canceled != 0)
                {
                    Volatile.Write(ref StreamSendCanceled, 1);
                    Console.Error.WriteLine(
                        "[EVENT] SEND_COMPLETE | CANCELED"
                    );
                }
                else
                {
                    Console.WriteLine(
                        "[EVENT] SEND_COMPLETE"
                    );
                }

                StreamSendCompleted.Set();
                break;
            }

            case QUIC_STREAM_EVENT_TYPE.PEER_SEND_SHUTDOWN:
                Console.WriteLine(
                    "[EVENT] PEER_SEND_SHUTDOWN"
                );
                break;

            case QUIC_STREAM_EVENT_TYPE.PEER_SEND_ABORTED:
                Console.Error.WriteLine(
                    "[EVENT] PEER_SEND_ABORTED"
                );
                break;

            case QUIC_STREAM_EVENT_TYPE.PEER_RECEIVE_ABORTED:
                Console.Error.WriteLine(
                    "[EVENT] PEER_RECEIVE_ABORTED"
                );
                break;

            case QUIC_STREAM_EVENT_TYPE.SEND_SHUTDOWN_COMPLETE:
                Console.WriteLine(
                    "[EVENT] SEND_SHUTDOWN_COMPLETE"
                );
                break;

            case QUIC_STREAM_EVENT_TYPE.SHUTDOWN_COMPLETE:
                Console.WriteLine(
                    "[EVENT] STREAM SHUTDOWN_COMPLETE"
                );

                StreamShutdownComplete.Set();
                break;
        }

        return 0;
    }
}
