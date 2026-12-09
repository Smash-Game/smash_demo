using Microsoft.Quic;

internal static class Program
{
    private static unsafe int Main()
    {
        QUIC_API_TABLE* apiTable = null;

        try
        {
            apiTable = MsQuic.Open();
            Console.WriteLine("MsQuic native library loaded.");
            Console.WriteLine("MsQuic API v2 initialized successfully.");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine("Failed to initialize MsQuic.");
            Console.Error.WriteLine(exception);
            return 1;
        }
        finally
        {
            if (apiTable != null)
            {
                MsQuic.Close(apiTable);
            }
        }
    }
}
