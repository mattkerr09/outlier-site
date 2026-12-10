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
        "Nano is the starting point on the smaller memory option. On the 16 GB option, Lite fits and Quick "
        "loads with swap. Keep the test short at first "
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
        "give the settings for the Plus run.",
    ),
    "M2": (
        "That helps set writing speed on the M2 Air, mini, and MacBook Pro once your model is in memory.",
        "M2 raises bandwidth from the base M1 and has the same bandwidth as the base M3. Moving to M2 Pro adds both "
        "bandwidth and another memory option. If you already have an M2, use your current RAM and model as the starting "
        "point for that comparison.",
        "The Mac catalog gives the base M2 Air, mini, and Pro the same RAM choices. If you are picking one for Core, "
        "read the memory field on the listing. Several configurations share the name M2, and Core runs with no "
        "memory to spare even on the highest one. If you keep large documents and other apps open, leave some room "
        "or start with a lighter tier.",
    ),
    "M2 Pro": (
        "That bandwidth helps the MacBook Pro write replies after the model fits in unified memory.",
        "A change from M1 Pro to M2 Pro leaves this bandwidth estimate where it was. Both have the same bandwidth "
        "in the catalog. The base M2 and M2 Max sit on either side of M2 Pro. Check the matching model row when "
        "comparing a MacBook Pro listing with a base M2 Mac.",
        "If you are choosing between Core and Quick on the larger M2 Pro build, both clear the catalog floor. "
        "Run the same short job on each when deciding which to use. The faster writing rate helps when you need a "
        "long reply. The answer itself tells you whether the model is a good match for the task. On the 16 GB build, "
        "Quick loads with swap.",
    ),
    "M2 Max": (
        "Its bandwidth helps predict writing speed once a model fits, and the RAM option can change which models start.",
        "The M2 Max and M1 Max have the same bandwidth in the catalog. The newer Max goes higher on RAM in the MacBook Pro "
        "listings here. M2 Pro has a lower bandwidth figure, and M2 Ultra moves more data per second in the Mac Studio.",
        "The middle and top M2 Max memory choices both run Outlier Plus by streaming experts from the SSD. "
        "If your work stays on Quick or Core, "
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
        "An M3 Pro on its larger option has space for Core and Vision. On the 18 GB option, Quick loads with swap. "
        "Compare the two laptops with whichever "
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
        "chip is settled. Core and Vision run at 24 GB with no memory to spare and fit comfortably at 32 GB. "
        "Quick loads with swap at 16 GB. If you are using local AI while you work in other apps, leave room for those "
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

READING_NOTES = {
    "M1": (
        "How to try a small model on an M1 you own",
        "Start with a task whose answer you can check. Give Nano a short set of notes and ask it to pull out "
        "three dates or turn the notes into a checklist. Check the dates against the notes before judging how "
        "fast the answer appeared. A fast answer with a missed date still takes time to fix. If you have the "
        "8 GB version, look at the fit column before trying a larger download. The same chip name also covers "
        "the 16 GB version, so a report from another M1 owner may describe a model your Mac has no room to load.",
        "If you are choosing among used M1 Macs for that task, ask whether the seller can show the memory size "
        "in About This Mac. Two listings may name the same chip but leave different room for a browser, notes "
        "and an Outlier chat. The catalog uses 68.25 GB/s for both sizes, so the speed estimate for Nano stays "
        "the same in this table. On the larger option, run the same checklist task in Lite before deciding if "
        "its answers are worth the extra wait. That gives you a better basis for comparing a used system with the one on your desk.",
    ),
    "M1 Pro": (
        "Deciding between the M1 Pro memory options",
        "For a writing task, pick an email you have already answered and remove anything private. Ask Lite for "
        "a fresh draft and mark the sentences you could use as written. If you can try the larger memory option, "
        "repeat the task with Quick or Core. Record which draft takes less editing. Since the models write at "
        "different rates, the first draft to finish may leave more work for you. If Lite is good enough for your "
        "usual mail, compare Lite itself across the laptops under consideration.",
        "For work with pictures, begin by checking the Vision row and the memory size in the listing. The smaller "
        "M1 Pro cannot run that tier under the fit rules used here. On the larger one, pick a screenshot with "
        "text you can read and ask Vision for a few items you know are present. Check its reading first. A result "
        "from that exercise includes the time it took the model to read the image before writing. The bandwidth "
        "table only describes the writing stage, so a screenshot task is better tested on the laptop than timed "
        "from the table alone.",
    ),
    "M1 Max": (
        "What you get from the larger M1 Max build",
        "If Core is your main model, both listed memory options can run it. Compare what you tend to leave open "
        "while you work. A short chat with everything else closed may feel fine on the smaller machine. If your "
        "usual session includes an editor, browser and notes, try the chat next to those apps. Send a follow-up "
        "before closing any of them. This is a better check of whether the smaller memory option suits your day "
        "than comparing the finish times from two empty desktops.",
        "If you want Plus, the choice changes because only the larger M1 Max reaches its catalog minimum. Before "
        "downloading it, open the Plus model page and check the disk space it needs. Leave room for the documents "
        "you want to keep on the Mac as well. The model reads from the SSD on this chip, which can affect the "
        "speed you see. Try a brief question first to see whether the wait fits the work you want to "
        "do. If you switch to Plus only for hard questions, you can still use Core for the shorter ones.",
    ),
    "M1 Ultra": (
        "How to read the test dates",
        "Linked dates lead to the benchmark notes. Nano's notes describe three timed runs in the app. "
        "A date without a link comes from Outlier's own test on one M1 Ultra, as listed in the model catalog. "
        "That is the source for the short Vision 3.8 run. "
        "The figures can help you choose a model to try "
        "first, but the rows do not give timings for the same task. If you want to use Vision to read a photo, "
        "time the whole request yourself and check that the answer picks up the details you care about. That "
        "gives you a result for the job you actually need done.",
        "If you already have a Studio, write down the app version and the model before you repeat a run. Use one "
        "saved prompt and make a note of any settings you change. Time the wait for the first words and the time "
        "it takes the reply to finish separately. This matters most when comparing a short answer with a longer "
        "one. For Plus, check the settings in the benchmark notes as part of that comparison. The catalog figure "
        "comes from the listed run, and different settings or storage use can change how the same Mac responds.",
    ),
    "M2": (
        "Choosing an M2 for replies while other apps are open",
        "Consider what you want the Mac to do during a chat. If a mini will sit on a desk beside your main machine, "
        "you might be able to leave it with only Outlier open. If an Air will be your only computer on a trip, try "
        "the chat with your notes and browser still running. Those are different memory needs even though the "
        "listed M2 bandwidth is the same. For Core, start by checking the highest memory option because the other "
        "listed sizes sit below its catalog minimum.",
        "One way to compare Lite with Core on that larger M2 is to give each the same paragraph and ask for a plain "
        "summary. Add a follow-up question about one detail and see how well the reply sticks to the source. Count "
        "the time it takes to read and fix the answer as well as the writing time. Lite may cover a short task "
        "without tying up as much memory. If Core gives you a better result, try the same pair of questions with "
        "the apps you would have open on an ordinary workday before settling on it.",
    ),
    "M2 Pro": (
        "When the M2 Pro fits your usual task",
        "A used listing may show an M2 Pro badge without giving the installed memory. For a chat model, ask the "
        "seller for that number before comparing offers. Quick loads with swap on the smaller choice, while "
        "Lite fits there. If the buyer mostly works through quick notes and short messages, a test of Lite on "
        "that machine is more useful than the speed in the Quick row. A long reply that makes heavy use of the "
        "SSD may give a different impression from a short test in an empty chat.",
        "On the larger build, you can compare Quick and Core with a task such as reorganizing meeting notes. "
        "Give both the same notes and ask for the owner and due date of each task. Then check how many entries "
        "you would have to correct before sending the list. If both work, the rate column helps explain how "
        "long you may be watching text appear. If only one gives you a list you trust, choose based on that "
        "difference first. The comparison with M1 Pro is simpler when you hold the model and memory size fixed. "
        "Those two chips start from the same bandwidth in the catalog.",
    ),
    "M2 Max": (
        "What to check before paying for more M2 Max memory",
        "Start with the row for your everyday model. For Quick or Core, the smallest M2 Max choice already "
        "clears the fit check. The next choices leave more room to keep other apps open. You can try this on "
        "a Mac you have access to by opening the files you usually work with, then asking two or three questions "
        "in the same chat. Keep the model fixed throughout. That trial can show whether the workload is tight "
        "on RAM even though its writing speed starts from the same chip figure on each build.",
        "If Plus is the reason you want a Max instead of a Pro, ask how much free space the laptop has after "
        "the apps and files you plan to keep. The larger M2 Max builds run Plus from storage, so the free space "
        "and the wait for a full reply are both worth checking. Try one question a smaller model struggles "
        "with. If the answer helps, decide whether it saves enough work to make that wait worthwhile. This is "
        "also a good way to compare the larger M2 Max with an available M1 Max without treating the newer "
        "name as a speed upgrade.",
    ),
    "M2 Ultra": (
        "Using the M1 Ultra tests to compare Studios",
        "When reading a test from the older Studio, match the model tier to the one you plan to use. If you "
        "want short summaries, check how many tokens Nano wrote in the timed test. A test of written "
        "output starts after the model has read its input. Your summary job may spend more time at the start "
        "if you feed it a longer document. Test with a document of the size you usually read so that first "
        "wait is part of the result you compare.",
        "If the reason for buying a Studio is to leave a model ready while you work, try the memory choice "
        "alongside the apps it will have to share the Mac with. For an M2 Ultra that will spend the day on "
        "Core, a whole work session is a better trial than opening a single empty chat. For a machine that "
        "will also run Plus, check the storage needs before you buy. Even the largest M2 Ultra option listed "
        "here sits below the memory needed to hold all of Plus in RAM. The table gives the same estimate "
        "for both Studios at the same bandwidth, so use actual trials to judge the wait on Plus.",
    ),
    "M3": (
        "Picking an M3 for short local tasks",
        "A short editing task is a useful place to begin on a base M3. Give Lite a paragraph and a clear "
        "request, such as shortening it without losing the dates or names. Read the result and then ask for "
        "one small change. Those two replies tell you more about an everyday chat than a long answer chosen "
        "just to test output speed. Check the RAM before you plan to use Lite. The smallest M3 options reach "
        "the Nano floor, while Lite needs more memory.",
        "If Core is why you are shopping, look for the highest RAM option in the model listing. An Air with "
        "a larger screen has the same bandwidth and memory choices as the smaller Air in this catalog. The "
        "screen gives you extra space for your text and notes, while the RAM choice decides whether Core can "
        "start. At its minimum, Core has no memory to spare under the fit check. Try the edit with your "
        "normal browser tabs open before you count on that setup for a long document. An iMac can be part "
        "of the same comparison if you work in one place.",
    ),
    "M3 Pro": (
        "When the extra M3 Pro memory helps",
        "The 18 GB and 36 GB choices call for different tests. On the smaller choice, try Lite with a few "
        "pages of notes, then ask Quick to answer the same question. If Quick takes longer than its writing "
        "estimate suggests, check whether the Mac is using swap during the reply. The space on the SSD used "
        "by swap is different from RAM, and disk work can change the wait. Seeing Quick load is only the "
        "first part of checking whether you would use it each day.",
        "Consider a larger M3 Pro if you need a model that can read pictures. Start with a real screenshot "
        "from your work and ask Vision to pick out specific details you can check. Ask one follow-up on the "
        "same image. Record how long it takes to get a correct answer to the whole task. That includes some "
        "time before the plain text speeds in this table apply. If you are also shopping for an M2 Pro, "
        "look at its fitted model and available RAM before using its higher bandwidth to decide. Pick the "
        "tier you will run first, then compare the laptops on the same job.",
    ),
    "M3 Max": (
        "How to read a speed range on a used M3 Max",
        "The two ends of the range describe different chip versions. A single Mac with one of those versions "
        "does not switch between the endpoints because you open a larger file. Ask the seller to confirm "
        "which chip version the listing covers. If you know only the Max name, compare the lower end with "
        "your current Mac first. If that would already give you the improvement you need, you can focus the "
        "rest of the search on installed memory and the condition of the laptop.",
        "For Plus shoppers, the fit columns narrow the search before you need to think about the speed range. "
        "The lighter builds listed here sit below the model's minimum. The ones that do run it still read "
        "from their SSD. Test a question that matters to you and watch the whole reply instead of timing a "
        "few words after it gets going. For lighter tiers, try repeating that kind of test across the versions "
        "you are considering. Keep the model, prompt and other open apps the same so you can make sense of a "
        "difference you see between the two MacBook Pro listings.",
    ),
    "M3 Ultra": (
        "Choosing a Studio for Plus and other work",
        "The small M3 Ultra in this catalog can run Plus without keeping all of its weights in memory. On "
        "the larger Studio options, Outlier's fit rules say the weights fit in RAM. That is a choice about "
        "where the model reads its data. It does not change the figure in the chip's bandwidth row. If you "
        "can test more than one Studio, use a Plus question that needs a long enough answer for you to see "
        "how steadily text arrives. Compare the wait for the first words separately from the rest of the reply.",
        "If the Studio is mostly for shorter jobs, pick one of those jobs and run it in the tier you expect "
        "to leave open. For example, take a set of notes you know well and see how often Core's answers need "
        "a correction before you send a summary. A model that already fits gets no higher bandwidth figure "
        "in this table when you buy more RAM. The larger choice can still matter if you need space for other "
        "apps while the chat is open. Keep those apps running during the test if that reflects your day.",
    ),
    "M4": (
        "What to compare across base M4 Macs",
        "If your local model will help with writing, try the same edit on an Air, mini or MacBook Pro you are "
        "considering. Use the same tier and ask it to keep the facts while shortening the text. Check the "
        "result, then try a second edit in the same chat while your other apps are open. The catalog uses the "
        "same bandwidth across these M4 Macs. A difference you see in a work session can depend on what else "
        "is running and how much unified memory it shares with the model.",
        "The memory choice becomes more important if you want to leave Vision available for pictures. On the "
        "24 GB build it runs with no memory to spare under the fit check. You can test that with a screenshot "
        "of the type you usually read, then try a follow-up while keeping your notes open. Compare with the "
        "32 GB build if you have access to both. Record the time for the whole request, including the wait "
        "before the first words. The speed shown in the table only covers the words once they start appearing.",
    ),
    "M4 Pro": (
        "What changes between the M4 Pro mini and laptop",
        "For a desk setup with an M4 Pro mini, start with the models you actually need every day. A test for "
        "Core might be a small set of notes that you turn into a brief. Run the same task on the MacBook Pro "
        "if you are choosing between them. Put the same amount of memory in the comparison and check the "
        "answers as well as the timing. The catalog puts these two machines at the same bandwidth. A writing "
        "estimate alone gives you little reason to move from one of these setups to the other.",
        "For Plus, compare the top memory options in the Mac table before looking at the writing speed. In the "
        "catalog listings, the mini can reach the model's minimum and the MacBook Pro tops out below it. "
        "If you try Plus on the mini, make space for the download and time a job you would otherwise use "
        "another model for. Test for quality and for how long you are happy to wait. The mini reads the "
        "model from the SSD, so a run of a smaller model in RAM will not tell you how Plus feels at the desk.",
    ),
    "M4 Max": (
        "Comparing M4 Max listings for the same model",
        "When two listings say M4 Max, ask for the exact chip option as well as the installed RAM. The "
        "writing estimates span different versions listed in the Mac catalog. You can use the lower end of "
        "the range to decide whether either version is worth a closer look. For Core, you have a choice of "
        "memory sizes that pass the fit check. One way to compare is to run the same task on each version "
        "while keeping the choice of model and the rest of your open apps as close as possible.",
        "If you plan to use Plus while working on larger files, check the RAM columns first. Some listed M4 "
        "Max options are below the minimum, while the ones that pass still use the SSD for this model. Try "
        "a question where you want a detailed response, and track when the reply starts and when it ends. "
        "Check whether the extra detail is worth the time to you. If most of your work is shorter, repeat "
        "the question in Core or Quick before using the Plus estimate to judge which chip to buy.",
    ),
}

METHOD_NOTES = {
    "M2": (
        "Start with the reading from the Studio test for the model you want. The base M2 gets a fraction of that "
        "writing rate. Divide its {bandwidth} by the Studio's {baseline:g} GB/s to get the fraction. Start in the "
        "column for the memory on your Mac. To check if a model stays in RAM, the Mac checker leaves another "
        "{working_set:g} GB on top of the download size. If it says to expect swap, some of the work lands on the drive."
    ),
    "M2 Pro": (
        "To estimate writing speed on M2 Pro, multiply the Studio's recorded rate by the ratio of {bandwidth} to "
        "{baseline:g} GB/s. Each date identifies the Studio test used for that model. The Mac checker adds "
        "{working_set:g} GB to the download size when checking how much space a model needs to stay "
        "in RAM. Quick can open on the smaller M2 Pro but still use the SSD as extra space."
    ),
    "M2 Max": (
        "The M2 Max estimate starts with a dated M1 Ultra test for each model. Divide {bandwidth} by "
        "{baseline:g} GB/s and multiply the test result by that fraction. This compares the part of a reply when "
        "words are appearing on screen. Use the memory columns to find a build that fits first. For tiers that stay "
        "in RAM, the Mac checker accounts for the download size plus {working_set:g} GB of working space."
    ),
}
