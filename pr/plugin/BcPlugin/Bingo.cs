using System;
using System.Linq;

namespace BeyondChaos.PR
{
    // bingoboingo's questions, as BC's own window asks them, and as they go to the generator (bc_seed.py --bingo):
    // "aims,5,n,1": the kinds of squares (abilities, items, monsters, spells), the grid's side, the difficulty, the cards.
    // The defaults are BC's.
    sealed class Bingo
    {
        public const string Flag = "bingoboingo";
        public static readonly (char Letter, string Name)[] Kinds = { ('a', "Abilities"), ('i', "Items"), ('m', "Monsters"), ('s', "Spells") };
        static readonly (char Letter, string Name)[] Levels = { ('e', "Easy"), ('n', "Normal"), ('h', "Hard") };

        string kinds = "aims";
        char difficulty = 'n';
        public int Size = 5, Cards = 1;

        public bool Has(char kind) => kinds.Contains(kind);
        public string DifficultyName => Levels.First(x => x.Letter == difficulty).Name;

        // on or off; the last kind stays (BC makes no seed without one)
        public void Toggle(char kind)
        {
            var now = new string(Kinds.Select(x => x.Letter).Where(c => c == kind ? !Has(c) : Has(c)).ToArray());
            if (now != "") kinds = now;
        }

        public void StepDifficulty(int dir)
        {
            int i = Array.FindIndex(Levels, x => x.Letter == difficulty);
            difficulty = Levels[(i + dir + Levels.Length) % Levels.Length].Letter;
        }

        public override string ToString() => $"{kinds},{Size},{difficulty},{Cards}";

        // back from ToString's text (a seed's, a saved flag set's); anything else keeps the defaults
        public static Bingo Parse(string text)
        {
            var b = new Bingo();
            var p = (text ?? "").Split(',');
            if (p.Length != 4) return b;
            var kinds = new string(Kinds.Select(x => x.Letter).Where(c => p[0].Contains(c)).ToArray());
            if (kinds != "") b.kinds = kinds;
            if (int.TryParse(p[1], out int size)) b.Size = Math.Clamp(size, 2, 7);
            if (p[2].Length == 1 && Levels.Any(x => x.Letter == p[2][0])) b.difficulty = p[2][0];
            if (int.TryParse(p[3], out int cards)) b.Cards = Math.Clamp(cards, 1, 99);
            return b;
        }
    }
}
