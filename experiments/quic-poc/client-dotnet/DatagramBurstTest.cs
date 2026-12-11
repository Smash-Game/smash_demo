using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using System.Threading;

internal static unsafe partial class Program
{
    private const string DatagramTestPrefix = "SMASHDG1|";

    private static readonly ConcurrentQueue<byte[]> DatagramReceivedQueue = new();

    private static int DatagramReceivedCallbackCount;
    private static int DatagramSendStateChangedCount;
    private static int DatagramLostSuspectCount;
    private static int DatagramLostDiscardedCount;

    private static void RunDatagramBurstTest()
    {
        int nextSequence = 0;
        int totalSent = 0;
        int totalUniqueReceived = 0;
        int totalLost = 0;
        int totalDuplicates = 0;
        int totalOutOfOrder = 0;
        int totalUnexpected = 0;

        foreach (int count in new[] { 10, 100, 1000 })
        {
            int firstSequence = nextSequence;
            int endSequence = firstSequence + count;
            nextSequence = endSequence;

            var receivedSequences = new HashSet<int>();
            int duplicateCount = 0;
            int outOfOrderCount = 0;
            int unexpectedCount = 0;
            int lastSequence = -1;

            Console.WriteLine();
            Console.WriteLine($"[DATAGRAM TEST] Starting burst: count={count}");

            for (int i = firstSequence; i < endSequence; i++)
            {
                byte[] payload = Encoding.ASCII.GetBytes(
                    $"{DatagramTestPrefix}{i:D8}"
                );

                SendDatagram(payload);
                totalSent++;
            }

            DateTime deadline = DateTime.UtcNow.AddSeconds(15);

            while (
                receivedSequences.Count < count &&
                DateTime.UtcNow < deadline
            )
            {
                if (!DatagramReceivedQueue.TryDequeue(out byte[]? receivedBytes))
                {
                    Thread.Sleep(1);
                    continue;
                }

                ProcessDatagramResponse(
                    receivedBytes,
                    firstSequence,
                    endSequence,
                    receivedSequences,
                    ref lastSequence,
                    ref duplicateCount,
                    ref outOfOrderCount,
                    ref unexpectedCount
                );

                while (DatagramReceivedQueue.TryDequeue(out receivedBytes))
                {
                    ProcessDatagramResponse(
                        receivedBytes,
                        firstSequence,
                        endSequence,
                        receivedSequences,
                        ref lastSequence,
                        ref duplicateCount,
                        ref outOfOrderCount,
                        ref unexpectedCount
                    );
                }
            }

            int receivedCount = receivedSequences.Count;
            int lostCount = count - receivedCount;

            totalUniqueReceived += receivedCount;
            totalLost += lostCount;
            totalDuplicates += duplicateCount;
            totalOutOfOrder += outOfOrderCount;
            totalUnexpected += unexpectedCount;

            Console.WriteLine(
                $"[DATAGRAM RESULT] expected={count} | sent={count} | " +
                $"received={receivedCount} | lost={lostCount} | " +
                $"duplicate={duplicateCount} | out_of_order={outOfOrderCount} | " +
                $"unexpected={unexpectedCount}"
            );
        }

        Console.WriteLine();
        Console.WriteLine(
            $"[DATAGRAM SUMMARY] sent={totalSent} | " +
            $"unique_received={totalUniqueReceived} | lost={totalLost} | " +
            $"duplicate={totalDuplicates} | out_of_order={totalOutOfOrder} | " +
            $"unexpected={totalUnexpected}"
        );

        WaitForPendingDatagramSends(TimeSpan.FromSeconds(15));

        Console.WriteLine(
            $"[DATAGRAM CALLBACKS] received={Volatile.Read(ref DatagramReceivedCallbackCount)} | " +
            $"send_state_events={Volatile.Read(ref DatagramSendStateChangedCount)} | " +
            $"lost_suspect={Volatile.Read(ref DatagramLostSuspectCount)} | " +
            $"lost_discarded={Volatile.Read(ref DatagramLostDiscardedCount)}"
        );

        if (totalLost != 0 || totalDuplicates != 0 || totalUnexpected != 0)
        {
            throw new InvalidOperationException(
                "QUIC DATAGRAM burst test detected loss, duplicates, or unexpected responses."
            );
        }

        Console.WriteLine("[SUCCESS] QUIC DATAGRAM burst tests passed.");
    }

    private static void ProcessDatagramResponse(
        byte[] payload,
        int firstSequence,
        int endSequence,
        HashSet<int> receivedSequences,
        ref int lastSequence,
        ref int duplicateCount,
        ref int outOfOrderCount,
        ref int unexpectedCount
    )
    {
        string message = Encoding.ASCII.GetString(payload);

        if (
            message.Length != DatagramTestPrefix.Length + 8 ||
            !message.StartsWith(DatagramTestPrefix, StringComparison.Ordinal) ||
            !int.TryParse(
                message.Substring(DatagramTestPrefix.Length),
                NumberStyles.None,
                CultureInfo.InvariantCulture,
                out int sequence
            )
        )
        {
            unexpectedCount++;
            return;
        }

        if (sequence < firstSequence || sequence >= endSequence)
        {
            unexpectedCount++;
            return;
        }

        if (!receivedSequences.Add(sequence))
        {
            duplicateCount++;
            return;
        }

        if (lastSequence >= 0 && sequence < lastSequence)
        {
            outOfOrderCount++;
        }

        lastSequence = sequence;
    }

    private static void WaitForPendingDatagramSends(TimeSpan timeout)
    {
        DateTime deadline = DateTime.UtcNow + timeout;

        while (
            PendingDatagramSends.Count != 0 &&
            DateTime.UtcNow < deadline
        )
        {
            Thread.Sleep(1);
        }

        int pendingCount = PendingDatagramSends.Count;

        Console.WriteLine(
            $"[DATAGRAM BUFFERS] pending={pendingCount}"
        );

        if (pendingCount != 0)
        {
            throw new TimeoutException(
                $"Timed out waiting for {pendingCount} DATAGRAM send buffers to be released."
            );
        }
    }
}
