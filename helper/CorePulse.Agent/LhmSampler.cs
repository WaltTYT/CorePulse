using System.Runtime.InteropServices;
using System.Text.Json;
using LibreHardwareMonitor.Hardware;
using Microsoft.Win32;

namespace CorePulse.Agent;

internal sealed class LhmSampler
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
    };

    private sealed class UpdateVisitor : IVisitor
    {
        public void VisitComputer(IComputer computer) => computer.Traverse(this);

        public void VisitHardware(IHardware hardware)
        {
            hardware.Update();
            foreach (var subHardware in hardware.SubHardware)
            {
                subHardware.Accept(this);
            }
        }

        public void VisitSensor(ISensor sensor)
        {
        }

        public void VisitParameter(IParameter parameter)
        {
        }
    }

    private sealed class MetricDto
    {
        public double? Value { get; init; }

        public string Name { get; init; } = string.Empty;
    }

    private sealed class CpuDto
    {
        public string Name { get; init; } = string.Empty;

        public string Status { get; init; } = "unavailable";

        public MetricDto? Temperature { get; init; }

        public MetricDto? Load { get; init; }
    }

    private sealed class GpuDto
    {
        public string Identifier { get; init; } = string.Empty;

        public string Name { get; init; } = string.Empty;

        public string Vendor { get; init; } = string.Empty;

        public string Status { get; init; } = "unavailable";

        public MetricDto? Load { get; init; }

        public MetricDto? Temperature { get; init; }

        public IReadOnlyList<MetricDto> Temperatures { get; init; } = Array.Empty<MetricDto>();

        public int? MemoryUsedMb { get; init; }

        public int? MemoryTotalMb { get; init; }

        public double? PowerW { get; init; }

        public double? FanRpm { get; init; }
    }

    private sealed class SnapshotDto
    {
        public string Type { get; init; } = "snapshot";

        public string Timestamp { get; init; } = string.Empty;

        public bool Elevated { get; init; }

        public bool PawnIo { get; init; }

        public string Status { get; init; } = "ok";

        public string Message { get; init; } = string.Empty;

        public CpuDto? Cpu { get; init; }

        public IReadOnlyList<GpuDto> Gpus { get; init; } = Array.Empty<GpuDto>();
    }

    private sealed class ErrorDto
    {
        public string Type { get; init; } = "error";

        public string Status { get; init; } = "error";

        public string Message { get; init; } = string.Empty;
    }

    private readonly Computer _computer;
    private readonly UpdateVisitor _visitor = new();
    private bool _opened;

    public LhmSampler()
    {
        _computer = new Computer
        {
            IsCpuEnabled = true,
            IsGpuEnabled = true,
        };
    }

    public string ReadSnapshot()
    {
        try
        {
            if (!_opened)
            {
                _computer.Open();
                _opened = true;
            }

            _computer.Accept(_visitor);

            var cpu = BuildCpu();
            var gpus = BuildGpus();

            return JsonSerializer.Serialize(
                new SnapshotDto
                {
                    Timestamp = DateTimeOffset.Now.ToString("O"),
                    Elevated = IsElevated(),
                    PawnIo = HasPawnIo(),
                    Status = cpu is not null || gpus.Count > 0 ? "ok" : "no_sensor",
                    Cpu = cpu,
                    Gpus = gpus,
                },
                JsonOptions);
        }
        catch (Exception ex)
        {
            return JsonSerializer.Serialize(
                new ErrorDto { Message = ex.GetType().Name + ": " + ex.Message },
                JsonOptions);
        }
    }

    public void Close()
    {
        if (!_opened)
        {
            return;
        }

        _opened = false;
        try
        {
            _computer.Close();
        }
        catch (Exception)
        {
        }
    }

    private CpuDto? BuildCpu()
    {
        var hardware = _computer.Hardware.FirstOrDefault(h => h.HardwareType == HardwareType.Cpu);
        if (hardware is null)
        {
            return null;
        }

        var temperature = PickTemperature(hardware, preferPackage: true);
        var load = PickLoad(hardware, "total");

        return new CpuDto
        {
            Name = hardware.Name,
            Status = temperature is not null || load is not null ? "ok" : "no_sensor",
            Temperature = temperature,
            Load = load,
        };
    }

    private List<GpuDto> BuildGpus()
    {
        var gpus = new List<GpuDto>();
        foreach (var hardware in _computer.Hardware)
        {
            var vendor = hardware.HardwareType switch
            {
                HardwareType.GpuNvidia => "nvidia",
                HardwareType.GpuAmd => "amd",
                HardwareType.GpuIntel => "intel",
                _ => string.Empty,
            };

            if (vendor.Length == 0)
            {
                continue;
            }

            var temperatures = hardware.Sensors
                .Where(s => s.SensorType == SensorType.Temperature && s.Value is not null)
                .Select(s => new MetricDto { Name = s.Name, Value = s.Value })
                .ToList();

            var temperature = PickTemperature(hardware, preferPackage: false);
            var load = PickLoad(hardware, "core");

            gpus.Add(new GpuDto
            {
                Identifier = hardware.Identifier.ToString(),
                Name = hardware.Name,
                Vendor = vendor,
                Status = temperature is not null || load is not null ? "ok" : "no_sensor",
                Load = load,
                Temperature = temperature,
                Temperatures = temperatures,
                MemoryUsedMb = PickMemory(hardware, "memory used"),
                MemoryTotalMb = PickMemory(hardware, "memory total"),
                PowerW = PickPower(hardware),
                FanRpm = PickFan(hardware),
            });
        }

        return gpus;
    }

    private static MetricDto? PickTemperature(IHardware hardware, bool preferPackage)
    {
        MetricDto? best = null;
        var bestScore = int.MinValue;

        foreach (var sensor in hardware.Sensors)
        {
            if (sensor.SensorType != SensorType.Temperature || sensor.Value is null)
            {
                continue;
            }

            var name = sensor.Name.ToLowerInvariant();
            var score = 0;

            if (preferPackage)
            {
                if (name.Contains("package"))
                {
                    score += 5;
                }

                if (name.Contains("tctl") || name.Contains("tdie"))
                {
                    score += 5;
                }

                if (name.Contains("die"))
                {
                    score += 4;
                }

                if (name.Contains("ccd"))
                {
                    score += 1;
                }
            }
            else
            {
                if (name.Contains("gpu core"))
                {
                    score += 6;
                }
                else if (name.Contains("core"))
                {
                    score += 4;
                }

                if (name.Contains("hot spot") || name.Contains("hotspot"))
                {
                    score -= 1;
                }

                if (name.Contains("memory junction"))
                {
                    score -= 2;
                }
            }

            if (name.Contains("core"))
            {
                score += 3;
            }

            if (score > bestScore)
            {
                best = new MetricDto { Name = sensor.Name, Value = sensor.Value };
                bestScore = score;
            }
        }

        return best;
    }

    private static MetricDto? PickLoad(IHardware hardware, string preferredKeyword)
    {
        MetricDto? fallback = null;
        foreach (var sensor in hardware.Sensors)
        {
            if (sensor.SensorType != SensorType.Load || sensor.Value is null)
            {
                continue;
            }

            var name = sensor.Name.ToLowerInvariant();
            if (name.Contains(preferredKeyword))
            {
                return new MetricDto { Name = sensor.Name, Value = sensor.Value };
            }

            fallback ??= new MetricDto { Name = sensor.Name, Value = sensor.Value };
        }

        return fallback;
    }

    private static int? PickMemory(IHardware hardware, string keyword)
    {
        double? value = null;

        foreach (var sensor in hardware.Sensors)
        {
            if (sensor.SensorType == SensorType.SmallData &&
                sensor.Value is not null &&
                sensor.Name.ToLowerInvariant().Contains(keyword))
            {
                value = sensor.Value;
                break;
            }
        }

        if (value is null)
        {
            foreach (var sensor in hardware.Sensors)
            {
                if (sensor.SensorType == SensorType.Data &&
                    sensor.Value is not null &&
                    sensor.Name.ToLowerInvariant().Contains(keyword))
                {
                    value = sensor.Value * 1024.0;
                    break;
                }
            }
        }

        return value is null ? null : (int?)Math.Round(value.Value);
    }

    private static double? PickPower(IHardware hardware)
    {
        double? fallback = null;
        foreach (var sensor in hardware.Sensors)
        {
            if (sensor.SensorType != SensorType.Power || sensor.Value is null)
            {
                continue;
            }

            var name = sensor.Name.ToLowerInvariant();
            if (name.Contains("package") || name.Contains("gpu power"))
            {
                return sensor.Value;
            }

            fallback ??= sensor.Value;
        }

        return fallback;
    }

    private static double? PickFan(IHardware hardware)
    {
        foreach (var sensor in hardware.Sensors)
        {
            if (sensor.SensorType == SensorType.Fan && sensor.Value is not null)
            {
                return sensor.Value;
            }
        }

        return null;
    }

    [DllImport("shell32.dll")]
    private static extern bool IsUserAnAdmin();

    private static bool IsElevated()
    {
        try
        {
            return IsUserAnAdmin();
        }
        catch (Exception)
        {
            return false;
        }
    }

    private static bool HasPawnIo()
    {
        try
        {
            using var key = Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Services\PawnIO");
            return key is not null;
        }
        catch (Exception)
        {
            return false;
        }
    }
}
