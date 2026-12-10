"""Reader notes for each chip, alongside the catalog tables."""

# Each entry finishes the quick answer, explains a comparison, and gives a way
# to use the numbers when choosing a Mac or a model.
NOTES = {
    "M1": (
        "That sets a rough pace for writing answers after a model fits in your Mac's RAM.",
        "The M1 Air and M1 mini have the same bandwidth in the Mac catalog. "
        "Moving from the Air to the mini does not raise this estimate. The M1 Pro is the first step up in this family, "
        "so compare that chip if writing speed is the reason you are looking beyond the base M1.",
        "If you are looking at a used M1, ask for the memory size before comparing the Air, mini, and iMac. "
        "Nano is the starting point on the smaller memory option. The larger option gives you a shot at Lite "
        "and Quick, with less room for other apps when you are at the memory floor. Keep the test short at first "
        "so you can see how writing feels before trying a long chat.",
    ),
    "M1 Pro": (
        "The extra bandwidth over M1 helps a model write faster once it fits in the MacBook Pro's RAM.",
        "The M2 Pro has the same bandwidth and RAM choices in the catalog. That makes the two Pro chips a useful "
        "case where the newer name does not change the table below. The M1 Max does move the bandwidth figure, "
        "and it gives you a higher RAM ceiling in the catalog.",
        "Look at RAM first if you are buying a used M1 Pro to run Core or Vision. The smaller memory choice "
        "falls below the floor for both. On the larger choice you can compare them with Lite on the same laptop. "
        "If you already like the answers from Lite, the rate for Lite is the useful row to compare against an M1 Max.",
    ),
    "M1 Max": (
        "That gives it more room to move model data each second than M1 Pro once the model is in RAM.",
        "The catalog gives the M2 Max the same bandwidth as M1 Max. If a model fits on both, the estimate is the "
        "same. The higher memory option on M2 Max gives you a different buying choice. Within the M1 line, "
        "the Ultra is the next step up in bandwidth.",
        "A used M1 Max MacBook Pro may have either memory option shown below. If you want to try Plus, check for "
        "the larger option and enough free space for the download. Plus can read model weights from the SSD on "
        "this Mac. A long Plus answer can be limited by disk reads, so give its bandwidth estimate less weight "
        "than the estimate for an in-memory tier such as Core.",
    ),
    "M1 Ultra": (
        "It is also the chip Outlier measured, so the table gives recorded writing speeds with their dates.",
        "M2 Ultra has the same bandwidth in the Mac catalog. It has a higher top memory option, which matters "
        "if the project needs more room. M1 Max sits below both on bandwidth. The Max has an overlapping RAM "
        "option with M1 Ultra, so the two numbers can lead to different buying decisions.",
        "The rates below come from Outlier's M1 Ultra runs listed in its model catalog. Read the dates alongside "
        "the rates. The rows come from different tests, and the prompts and run lengths vary. If you are comparing "
        "a short Nano reply with a long Plus session, the table gives you a starting point. The benchmark notes "
        "explain the tests, including which Plus settings were used.",
    ),
    "M2": (
        "That helps set writing speed on the M2 Air, mini, and MacBook Pro once your model is in memory.",
        "M2 raises bandwidth from the base M1 and has the same bandwidth as the base M3. Moving to M2 Pro adds both "
        "bandwidth and another memory option. If you already have an M2, use your current RAM and model as the starting "
        "point for that comparison.",
        "The Mac catalog gives the base M2 Air, mini, and Pro the same RAM choices. If you are picking one for Core, "
        "read the memory field on the listing. Several configurations share the name M2, and Core is only at the "
        "catalog floor even on the highest one. If you keep large documents and other apps open, leave some room "
        "or start with a lighter tier.",
    ),
    "M2 Pro": (
        "That bandwidth helps the MacBook Pro write replies after the model fits in unified memory.",
        "A change from M1 Pro to M2 Pro leaves this bandwidth estimate where it was. Both have the same bandwidth "
        "in the catalog. The base M2 and M2 Max sit on either side of M2 Pro. Check the matching model row when "
        "comparing a MacBook Pro listing with a base M2 Mac.",
        "If you are choosing between Core and Quick on the larger M2 Pro build, both clear the catalog floor. "
        "Run the same short job on each when deciding which to use. The faster writing rate helps when you need a "
        "long reply. The answer itself tells you whether the model is a good match for the task. On the smaller build, "
        "Quick is already at its memory floor.",
    ),
    "M2 Max": (
        "Its bandwidth helps predict writing speed once a model fits, and the RAM option can change which models start.",
        "The M2 Max and M1 Max have the same bandwidth in the catalog. The newer Max goes higher on RAM in the MacBook Pro "
        "listings here. M2 Pro has a lower bandwidth figure, and M2 Ultra moves more data per second in the Mac Studio.",
        "The middle and top M2 Max memory choices both clear the Outlier Plus start floor. They also sit below the catalog "
        "guide's cutoff for holding all Plus weights in RAM, so allow for SSD reads. If your work stays on Quick or Core, "
        "the lighter memory choices are worth a look. The bandwidth estimate for a tier stays the same on those choices "
        "once that tier has enough room.",
    ),
    "M2 Ultra": (
        "It shares M1 Ultra's bandwidth, so the estimate copies that baseline rate without becoming an M2 Ultra measurement.",
        "The previous Ultra has the same listed bandwidth, and the M2 Max is the closer step down within the M2 line. "
        "The Max overlaps on memory size, so a model may fit on both even when the estimates for writing it are different.",
        "If you are picking an M2 Ultra Mac Studio, compare all of its RAM options on the same tier. "
        "The highest option gives more space for your apps and chat, but the catalog gives it the same bandwidth "
        "as the smallest option. The M1 Ultra run is a useful point of reference. It cannot tell you what a session "
        "on a particular used M2 Ultra will do with other work running on the machine.",
    ),
    "M3": (
        "That bandwidth gives the base M3 Air and iMac the same writing estimate for a model that fits.",
        "M3 and M2 share a bandwidth figure and the same cataloged RAM values. M3 Pro moves up on both measures. "
        "If the extra speed is what you are shopping for, compare the same tier on those chips. Changing tiers at "
        "the same time makes it harder to tell which difference helped.",
        "Both cataloged M3 Air sizes have the same RAM choices. The screen size can change which Air you want "
        "to carry, while the memory size decides which Outlier models you can try on it. For a smaller build, "
        "start by reading the Nano and Lite rows. The iMac gives you a desk option with the same bandwidth "
        "if you prefer a fixed place to work.",
    ),
    "M3 Pro": (
        "That tells you about writing speed once a model fits in the MacBook Pro.",
        "M3 Pro is a case where the Pro chip in a newer generation has a lower memory bandwidth figure. The M2 Pro "
        "above it on bandwidth has a lower RAM ceiling in our catalog. Within M3, the base chip is below it and "
        "M3 Max is higher even at the low end of its listed range.",
        "If the choice is between an M2 Pro and an M3 Pro, check how much memory is in each listing. "
        "An M3 Pro on its larger option has space for Core and Vision. The smaller option can start Quick, "
        "though a long chat or other apps can use up the spare room. Compare the two laptops with whichever "
        "model you actually want to use.",
    ),
    "M3 Max": (
        "That range gives a low and high estimate for writing replies once the model fits.",
        "The range tops out at the M2 Max figure in the catalog, so the Max name alone is a poor way to choose "
        "between used laptops. M3 Pro sits below the range. The catalog puts M3 Ultra above it in the Mac Studio "
        "if you also have room for a desktop.",
        "Ask for the exact chip configuration and the installed RAM before buying an M3 Max MacBook Pro. "
        "A Max listing with a large RAM figure can give your model more space. Use the bandwidth for that exact "
        "chip version when you compare writing rates. For Vision, remember that these are estimates for writing "
        "text during a reply. Reading an image is an earlier part of the job.",
    ),
    "M3 Ultra": (
        "That sets the estimate for writing speed on a Mac Studio once the model is in memory.",
        "M3 Ultra moves a little more data per second than M2 Ultra in the catalog. The upper RAM options "
        "are the bigger change when choosing a Mac Studio for a large model. Within M3, the Max sits below "
        "it on bandwidth and shares part of its memory range.",
        "If you are comparing Studio builds for Plus, read the memory row before the speed row. The smaller "
        "M3 Ultra option starts Plus with SSD streaming. The larger options can hold all the weights in RAM "
        "under Outlier's fit rules. They share a catalog bandwidth figure, but disk reads can change what you "
        "see in use. The estimate cannot measure that difference.",
    ),
    "M4": (
        "On an M4 Mac, that helps set how fast an answer keeps coming after the model fits.",
        "Base M4 moves more data per second than base M3 in the Mac catalog. M4 Pro goes higher again. An Air "
        "and a mini with the base M4 start from the same figure here, so compare their memory options and the "
        "kind of work you do before paying for a different machine.",
        "The base M4 has enough memory options in the catalog to make the RAM check worth doing even if the "
        "chip is settled. Core and Vision clear their floor on the larger builds. Quick is already at its floor "
        "on the smallest build. If you are using local AI while you work in other apps, leave room for those "
        "before counting on the speed in the table.",
    ),
    "M4 Pro": (
        "The mini and MacBook Pro share that bandwidth, so the same writing estimate applies once the model fits.",
        "The M3 Pro has less bandwidth than M4 Pro in the catalog. M4 Pro also falls between base M4 and the "
        "two ends of the M4 Max range. Those comparisons give you a reason to consider the Pro even when a "
        "base M4 build already has enough RAM for your model.",
        "The top mini and the top MacBook Pro memory options differ in the catalog even though they share a chip. "
        "If you are shopping for Plus, the largest listed mini reaches the minimum. It would still use SSD "
        "streaming. If you are shopping for Core instead, both Macs clear the floor, so use the same writing "
        "estimate and pick the one that suits how you work.",
    ),
    "M4 Max": (
        "The exact M4 Max version sets where it falls in that range, which matters once your model fits.",
        "Even the low end of M4 Max is above the top M3 Max bandwidth in the catalog. The gap is smaller at "
        "the low end than at the high end, so use both ends of the table if you only know the chip name. "
        "M4 Pro gives you the step down within the M4 line.",
        "For a MacBook Pro you plan to keep on your desk, check the bandwidth of the exact build alongside "
        "the memory choice. If you only need Core, the catalog's smallest M4 Max build clears its floor. "
        "More memory can help with longer conversations and other work. It is the version of the chip that "
        "sets the bandwidth used for the writing estimate.",
    ),
}
