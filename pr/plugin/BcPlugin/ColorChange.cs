using System;
using System.Linq;
using System.Text.Json;

namespace BeyondChaos.PR
{
    // One of Beyond Chaos's colour changes, as the generator keeps it (tools/bc_opening.py): each new channel is one of
    // the old ones, then the middle one of the three moves towards the lowest or the highest. With a list of 94 the
    // channels are picked by the colour's brightness (red + green + blue, 0..31 each: the SNES's steps).
    sealed class ColorChange
    {
        string[] swaps;
        int middle;

        internal static ColorChange Parse(JsonElement e)
        {
            var swap = e.GetProperty("swap");
            var c = new ColorChange
            {
                swaps = swap.ValueKind == JsonValueKind.Array ? swap.EnumerateArray().Select(x => x.GetString()).ToArray() : new[] { swap.GetString() },
                middle = e.GetProperty("middle").GetInt32(),
            };
            if (c.swaps.Length != 1 && c.swaps.Length != 94) throw new FormatException($"{c.swaps.Length} swaps");
            if (c.swaps.Any(s => s == null || s.Length != 3 || s.Any(ch => ch < '0' || ch > '2'))) throw new FormatException("a swap that isn't three channels");
            return c;
        }

        internal (byte R, byte G, byte B) Of(byte r, byte g, byte b)
        {
            var from = new[] { r, g, b };
            var swap = swaps[swaps.Length == 1 ? 0 : (r >> 3) + (g >> 3) + (b >> 3)];
            var to = new int[3];
            for (int i = 0; i < 3; i++) to[i] = from[swap[i] - '0'];
            int low = to.Min(), high = to.Max(), mid = to.Sum() - low - high;
            double part = Math.Abs(middle) / 90.0;
            to[Array.IndexOf(to, mid)] = (int)Math.Round((1 - part) * mid + part * (middle < 0 ? low : high));
            return ((byte)to[0], (byte)to[1], (byte)to[2]);
        }
    }
}
