
using System;
using System.Net;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Threading;
using Microsoft.Quic;

internal static unsafe class Program
{
    private const int Port = 8766;
    private const string AlpnName = "smash-poc";

    private static readonly ManualResetEventSlim StopCompleted = new(false);

    private static int Main()
    {
        QUIC_API_TABLE* apiTable = null;
        QUIC_HANDLE* registration = null;
        QUIC_HANDLE* listener = null;

        IntPtr appNameMemory = IntPtr.Zero;
        bool listenerStarted = false;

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

            // 3. Listener
            status = apiTable->ListenerOpen(
                registration,
                &ListenerCallback,
                null,
                &listener
            );

            CheckStatus(status, "ListenerOpen");
            Console.WriteLine("[OK] Listener opened.");

            // 4. ALPN
            byte* alpnBytes = stackalloc byte[]
            {
                (byte)'s',
                (byte)'m',
                (byte)'a',
                (byte)'s',
                (byte)'h',
                (byte)'-',
                (byte)'p',
                (byte)'o',
                (byte)'c'
            };

            QUIC_BUFFER alpn = new()
            {
                Length = (uint)AlpnName.Length,
                Buffer = alpnBytes
            };

            // 5. IPv4 address: 0.0.0.0:8766
            QuicAddr address = default;
            address.Family = MsQuic.QUIC_ADDRESS_FAMILY_INET;

            address.Ipv4.sin_port = unchecked(
                (ushort)IPAddress.HostToNetworkOrder((short)Port)
            );

            // sin_addr is zero-initialized: 0.0.0.0

            // 6. Start Listener
            status = apiTable->ListenerStart(
                listener,
                &alpn,
                1,
                &address
            );

            CheckStatus(status, "ListenerStart");
            listenerStarted = true;

            Console.WriteLine();
            Console.WriteLine("======================================");
            Console.WriteLine(" Smash QUIC Listener");
            Console.WriteLine("======================================");
            Console.WriteLine($" Address : 0.0.0.0:{Port}");
            Console.WriteLine($" ALPN    : {AlpnName}");
            Console.WriteLine(" Status  : LISTENING");
            Console.WriteLine();
            Console.WriteLine("Press Ctrl+C to stop.");
            Console.WriteLine("======================================");

            using ManualResetEventSlim shutdownRequested = new(false);

            ConsoleCancelEventHandler cancelHandler = (_, e) =>
            {
                e.Cancel = true;
                shutdownRequested.Set();
            };

            Console.CancelKeyPress += cancelHandler;

            try
            {
                shutdownRequested.Wait();
            }
            finally
            {
                Console.CancelKeyPress -= cancelHandler;
            }

            Console.WriteLine("[INFO] Shutdown requested.");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine("[ERROR] Listener test failed.");
            Console.Error.WriteLine(exception);
            return 1;
        }
        finally
        {
            // 7. Stop and close Listener
            if (listener != null)
            {
                if (listenerStarted)
                {
                    apiTable->ListenerStop(listener);

                    if (StopCompleted.Wait(TimeSpan.FromSeconds(10)))
                    {
                        Console.WriteLine("[OK] Listener stop completed.");
                    }
                    else
                    {
                        Console.Error.WriteLine(
                            "[WARN] Listener STOP_COMPLETE timeout."
                        );
                    }
                }

                apiTable->ListenerClose(listener);
                Console.WriteLine("[OK] Listener closed.");
            }

            // 8. Close Registration
            if (registration != null)
            {
                apiTable->RegistrationClose(registration);
                Console.WriteLine("[OK] Registration closed.");
            }

            // 9. Close MsQuic API
            if (apiTable != null)
            {
                MsQuic.Close(apiTable);
                Console.WriteLine("[OK] MsQuic API closed.");
            }

            if (appNameMemory != IntPtr.Zero)
            {
                Marshal.FreeCoTaskMem(appNameMemory);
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
    private static int ListenerCallback(
        QUIC_HANDLE* listener,
        void* context,
        QUIC_LISTENER_EVENT* listenerEvent
    )
    {
        switch (listenerEvent->Type)
        {
            case QUIC_LISTENER_EVENT_TYPE.NEW_CONNECTION:
                Console.WriteLine("[EVENT] NEW_CONNECTION");
                break;

            case QUIC_LISTENER_EVENT_TYPE.STOP_COMPLETE:
                Console.WriteLine("[EVENT] STOP_COMPLETE");
                StopCompleted.Set();
                break;

            case QUIC_LISTENER_EVENT_TYPE.DOS_MODE_CHANGED:
                Console.WriteLine("[EVENT] DOS_MODE_CHANGED");
                break;
        }

        return 0;
    }
}
