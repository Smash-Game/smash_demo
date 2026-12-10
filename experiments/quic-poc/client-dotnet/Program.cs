
using System;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using Microsoft.Quic;

internal static unsafe class Program
{
    private const ushort Port = 8766;
    private const string Host = "127.0.0.1";
    private const string AlpnName = "smash-poc";

    private static readonly ManualResetEventSlim ConnectionConnected = new(false);
    private static readonly ManualResetEventSlim ConnectionShutdownComplete = new(false);

    private static string? NegotiatedAlpn;

    private static int Main()
    {
        QUIC_API_TABLE* apiTable = null;
        QUIC_HANDLE* registration = null;
        QUIC_HANDLE* configuration = null;
        QUIC_HANDLE* connection = null;

        IntPtr appNameMemory = IntPtr.Zero;
        IntPtr serverNameMemory = IntPtr.Zero;

        try
        {
            // 1. MsQuic API initialization
            apiTable = MsQuic.Open();
            Console.WriteLine("[OK] MsQuic API initialized.");

            // 2. Registration
            appNameMemory = Marshal.StringToCoTaskMemUTF8("Smash.Quic.Poc");

            QUIC_REGISTRATION_CONFIG registrationConfig = new()
            {
                AppName = (sbyte*)appNameMemory,
                ExecutionProfile = QUIC_EXECUTION_PROFILE.LOW_LATENCY
            };

            int status = apiTable->RegistrationOpen(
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

            // 4. Configuration
            QUIC_SETTINGS* settings = null;

            status = apiTable->ConfigurationOpen(
                registration,
                &alpn,
                1,
                settings,
                0,
                null,
                &configuration
            );

            CheckStatus(status, "ConfigurationOpen");
            Console.WriteLine("[OK] Configuration opened.");

            // 5. Client TLS credentials
            // Do not disable certificate validation.
            QUIC_CREDENTIAL_CONFIG credential = new()
            {
                Type = QUIC_CREDENTIAL_TYPE.NONE,
                Flags = QUIC_CREDENTIAL_FLAGS.CLIENT
            };

            status = apiTable->ConfigurationLoadCredential(
                configuration,
                &credential
            );

            CheckStatus(status, "ConfigurationLoadCredential");
            Console.WriteLine("[OK] Client credentials configured.");

            // 6. Connection
            status = apiTable->ConnectionOpen(
                registration,
                &ConnectionCallback,
                null,
                &connection
            );

            CheckStatus(status, "ConnectionOpen");
            Console.WriteLine("[OK] Connection opened.");

            // 7. Start connection
            serverNameMemory = Marshal.StringToCoTaskMemUTF8(Host);

            status = apiTable->ConnectionStart(
                connection,
                configuration,
                (ushort)MsQuic.QUIC_ADDRESS_FAMILY_INET,
                (sbyte*)serverNameMemory,
                Port
            );

            // ConnectionStart may return QUIC_STATUS_PENDING.
            // The actual result is delivered through connection events.
            if (status != 0 && status != 0x000703E5)
            {
                CheckStatus(status, "ConnectionStart");
            }

            if (status == 0x000703E5)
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

            // 8. Wait for connection or shutdown
            int waitResult = WaitHandle.WaitAny(
                new WaitHandle[]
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

            // 9. Verify negotiated ALPN
            Console.WriteLine($"[INFO] Negotiated ALPN: {NegotiatedAlpn}");

            if (NegotiatedAlpn != AlpnName)
            {
                throw new InvalidOperationException(
                    $"ALPN mismatch. Expected={AlpnName}, Actual={NegotiatedAlpn}"
                );
            }

            Console.WriteLine("[OK] ALPN verified.");

            // 10. Read TLS handshake information
            QUIC_HANDSHAKE_INFO handshakeInfo = default;

            uint handshakeInfoLength =
                (uint)sizeof(QUIC_HANDSHAKE_INFO);

            status = apiTable->GetParam(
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
            Console.WriteLine(
                $" Protocol     : {handshakeInfo.TlsProtocolVersion}"
            );
            Console.WriteLine(
                $" Cipher       : {handshakeInfo.CipherAlgorithm}"
            );
            Console.WriteLine(
                $" Cipher Suite : {handshakeInfo.CipherSuite}"
            );
            Console.WriteLine(
                $" Key Exchange : {handshakeInfo.KeyExchangeAlgorithm}"
            );

            if (handshakeInfo.TlsProtocolVersion != QUIC_TLS_PROTOCOL_VERSION.TLS_1_3)
            {
                throw new InvalidOperationException(
                    "TLS 1.3 was not negotiated."
                );
            }

            Console.WriteLine("[OK] TLS 1.3 verified.");

            Console.WriteLine();
            Console.WriteLine("[SUCCESS] QUIC handshake test passed.");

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
            // 11. Shutdown and close connection
            if (connection != null)
            {
                if (!ConnectionShutdownComplete.IsSet)
                {
                    apiTable->ConnectionShutdown(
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

                if (ConnectionShutdownComplete.IsSet)
                {
                    apiTable->ConnectionClose(connection);
                    Console.WriteLine("[OK] Connection closed.");
                }
                else
                {
                    Console.Error.WriteLine(
                        "[WARN] Connection handle was not closed because shutdown did not complete."
                    );
                }
            }

            // 12. Close configuration
            if (configuration != null &&
                (connection == null || ConnectionShutdownComplete.IsSet))
            {
                apiTable->ConfigurationClose(configuration);
                Console.WriteLine("[OK] Configuration closed.");
            }

            // 13. Close registration
            if (registration != null &&
                (connection == null || ConnectionShutdownComplete.IsSet))
            {
                apiTable->RegistrationClose(registration);
                Console.WriteLine("[OK] Registration closed.");
            }

            // 14. Close MsQuic API
            if (apiTable != null &&
                (connection == null || ConnectionShutdownComplete.IsSet))
            {
                MsQuic.Close(apiTable);
                Console.WriteLine("[OK] MsQuic API closed.");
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

    private static void CheckStatus(int status, string operation)
    {
        if (status != 0)
        {
            throw new InvalidOperationException(
                $"{operation} failed: 0x{status:X8}"
            );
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
                var shutdown = connectionEvent->SHUTDOWN_INITIATED_BY_TRANSPORT;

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
                ConnectionShutdownComplete.Set();
                break;
        }

        return 0;
    }
}
