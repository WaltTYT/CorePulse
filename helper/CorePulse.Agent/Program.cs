using System.IO.Pipes;
using System.Text;
using System.Text.Json;

namespace CorePulse.Agent;

internal static class Program
{
    private const string PipeName = "CorePulse.LhmAgent";

    private static int Main()
    {
        var sampler = new LhmSampler();
        var stop = false;

        try
        {
            while (!stop)
            {
                using var server = new NamedPipeServerStream(
                    PipeName,
                    PipeDirection.InOut,
                    1,
                    PipeTransmissionMode.Byte,
                    PipeOptions.None);

                try
                {
                    server.WaitForConnection();
                }
                catch (IOException)
                {
                    break;
                }

                var reader = new StreamReader(server, new UTF8Encoding(false), false, 4096, leaveOpen: true);
                var writer = new StreamWriter(server, new UTF8Encoding(false), 4096, leaveOpen: true)
                {
                    AutoFlush = true,
                };

                try
                {
                    string? line;
                    while ((line = reader.ReadLine()) is not null)
                    {
                        var command = ReadCommand(line);
                        switch (command)
                        {
                            case "sample":
                                writer.WriteLine(sampler.ReadSnapshot());
                                break;
                            case "shutdown":
                                writer.WriteLine("{\"type\":\"ack\"}");
                                stop = true;
                                break;
                            default:
                                writer.WriteLine("{\"type\":\"error\",\"status\":\"bad_command\",\"message\":\"unknown command\"}");
                                break;
                        }

                        if (stop)
                        {
                            break;
                        }
                    }
                }
                catch (IOException)
                {
                }
                finally
                {
                    try
                    {
                        writer.Dispose();
                    }
                    catch (Exception)
                    {
                    }

                    try
                    {
                        reader.Dispose();
                    }
                    catch (Exception)
                    {
                    }
                }

                try
                {
                    if (server.IsConnected)
                    {
                        server.Disconnect();
                    }
                }
                catch (IOException)
                {
                }
            }
        }
        finally
        {
            sampler.Close();
        }

        return 0;
    }

    private static string ReadCommand(string line)
    {
        try
        {
            using var doc = JsonDocument.Parse(line);
            if (doc.RootElement.ValueKind == JsonValueKind.Object &&
                doc.RootElement.TryGetProperty("cmd", out var cmd) &&
                cmd.ValueKind == JsonValueKind.String)
            {
                return (cmd.GetString() ?? string.Empty).Trim().ToLowerInvariant();
            }
        }
        catch (JsonException)
        {
        }

        return string.Empty;
    }
}
