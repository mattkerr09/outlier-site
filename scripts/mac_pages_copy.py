"""Buying notes for the generated Mac guides. Figures come from the catalogs."""

MAC_NOTES = {
    "m1-macbook-air": (
        "Start with the memory in the Air you have. The outside looks the same across memory options, so a secondhand "
        "listing that just says M1 Air leaves out the detail that decides whether Lite will load. Ask for a picture "
        "of About This Mac before you pay. The fanless design makes this an easy Mac to use in a quiet room. "
        "The speed estimate uses memory bandwidth and does not account for heat during a long session.",
        "If you already own the smaller Air, try Nano on a real prompt before you price a replacement. If you "
        "need Core or Vision, shop for a different Mac. This Air never had a memory option that reaches their floor.",
    ),
    "m1-macbook-pro-13": (
        "The M1 in this MacBook Pro is the base chip. A seller may call it an M1 Pro because the laptop has "
        "Pro in its name. Check About This Mac for the actual chip. The active cooling is a hardware difference "
        "from the M1 Air, but the bandwidth method gives both Macs the same rate. We have no timed run here to "
        "tell you what the fan changes in a long session.",
        "On the higher-memory model you have the choice of Lite or Quick. Lite has more room above its catalog "
        "minimum. Start there if you plan to keep a browser or editor open beside the chat.",
    ),
    "m1-mac-mini": (
        "A used M1 mini can be a sensible way to try Nano at a desk you already have. Ask for the memory in "
        "the listing and make sure you have a display and input devices for the desktop. The case tells you "
        "very little about which models fit. A higher-memory mini reaches the same tier floors as the M1 "
        "laptops with that memory, and the bandwidth estimate is the same too.",
        "If your plan involves the larger chat or image tier, compare the mini with a newer mini before you buy "
        "extra storage. Clearing a drive makes room for the download. Core and Vision still need more unified memory.",
    ),
    "m1-imac": (
        "The M1 iMac is an all-in-one desktop. If you want the built-in display, compare it with another iMac "
        "before you compare it with a faster chip in a bare desktop. Look at the memory field on the listing "
        "even if the chip and case match a machine you already know. Both memory options in the Mac list use "
        "the same bandwidth estimate, but they give you different models to try.",
        "For a Mac already on your desk, start with a short prompt in Nano. A higher-memory iMac opens Lite "
        "and Quick. For Core or Vision, see which newer all-in-one configurations clear both floors.",
    ),
    "m1-pro-macbook-pro": (
        "This is the MacBook Pro with an M1 Pro chip. The base M1 MacBook Pro is a different machine with "
        "a different set of memory options. The higher-memory M1 Pro is worth asking for if you use both "
        "text and image models. The lower-memory version keeps Nano and Lite available, but leaves you on "
        "the line for Quick. Ask for the memory as well as the chip name when you buy used.",
        "Compare it with the M2 Pro by memory and bandwidth before paying for a newer badge. In these tables, "
        "the two Pros have the same limits and projected rates. Buy based on the other differences you need.",
    ),
    "m1-max-macbook-pro": (
        "The two memory choices in the M1 Max laptop split at the point where Plus becomes available. Both "
        "can start Core and Vision, so a buyer who wants either of those tiers may have little reason to "
        "pay for the larger option just for model access. If you want to try Plus, ask the seller to confirm "
        "the unified memory on the actual laptop. The M1 Max label alone does not give that answer.",
        "There is a second check for Plus. Compare the free disk space with its download size. A Mac can "
        "meet the memory floor and still have too little disk space for the files you want to keep.",
    ),
    "m1-ultra-mac-studio": (
        "This is the Mac used for the speed measurements. Those rates are a record of runs on one M1 Ultra, "
        "so they do not compare the two Studio memory options against each other. Both options clear all "
        "six model floors. The smaller one sits at the Plus floor. The larger one gives other apps more "
        "room to stay open, while Plus still uses the SSD for experts.",
        "If you are buying the Studio for Plus, the existing Plus setup guide covers that use on this chip. "
        "Use this page to see the other tiers you can run on the same desktop and how much disk they take.",
    ),
    "m2-macbook-air": (
        "An M2 Air with the smallest memory option has a straightforward choice in this lineup. Start with "
        "Nano. The middle option opens Lite and lets you try Quick at its floor. Look for the largest "
        "option if you need Core for text or Vision for images. The chip name stays the same as you move "
        "up the list, so a seller who lists only the chip has left out the buying decision.",
        "Compare the M2 Air with the M2 MacBook Pro if you want a laptop. The Air has no fan. Equal "
        "estimates here follow from equal bandwidth, and tell you nothing about the length of a sustained run.",
    ),
    "m2-macbook-pro-13": (
        "The Pro in this laptop's name refers to the MacBook. Its chip is the base M2. The M2 Pro chip "
        "belongs in a different guide. This distinction matters on a used listing because the base M2 "
        "laptop has a smaller set of memory options. Check the chip and the memory before you look at "
        "the table. You need both to pick the right row.",
        "This model has active cooling. The M2 Air shares its bandwidth and the same memory choices, "
        "so it has the same projections here. We use the same rate for both and leave heat out of it.",
    ),
    "m2-mac-mini": (
        "Read the chip name on an M2 mini listing in full. The base M2 has the same bandwidth as the "
        "base M2 laptops. It makes sense to compare their model fit if you already own one, but if "
        "you are shopping for a mini to run Core alongside other apps, pay close attention to the "
        "memory. Core starts only on the largest memory option in this mini's row.",
        "A desktop listed with a big SSD can still have the small memory option. Check both fields "
        "before buying. A larger drive can keep more model files, while more unified memory changes "
        "which models will start.",
    ),
    "m2-pro-macbook-pro": (
        "On this MacBook Pro, the bigger of the two memory choices is the one to look for if you "
        "already know you want Core or Vision. The smaller one reaches Quick. That is a useful place "
        "to start on a machine you own, especially if you want to try a model above Lite before you "
        "spend money. Check the amount of memory on a used laptop carefully. Both choices carry the same chip name.",
        "The M2 Max is the nearby laptop to check for Plus. Moving from a lower-memory M2 Pro to the "
        "higher option helps the text and image tiers but leaves Plus outside the list for this chip.",
    ),
    "m2-max-macbook-pro": (
        "For this M2 Max, the memory decision starts with whether you need Plus at all. Core and Vision "
        "clear their floors on the smallest configuration in the Mac list. Plus needs one of the larger "
        "ones. Compare those larger versions if you want to keep other software open while you chat. "
        "The higher capacity gives you room above the floor, with the same listed bandwidth.",
        "Read the disk number before you commit to running Plus away from home. Its model files are "
        "large, and the SSD helps run it on every listed memory choice for this Mac that reaches the floor.",
    ),
    "m2-ultra-mac-studio": (
        "The M2 Ultra Studio shares the M1 Ultra's bandwidth in the Mac list. The calculation comes out "
        "the same at that bandwidth, but the status is different. The M1 Ultra numbers came from a "
        "timed run. The M2 Ultra rates come from arithmetic. Buy the larger memory option if you want "
        "the space, rather than assuming it changes the rate in the table.",
        "All listed configurations start Plus. Even the largest one here has less memory than the "
        "size of the Plus download, so consider the M3 Ultra Studio options if keeping its weights "
        "fully in memory is part of the purchase.",
    ),
    "m3-macbook-air-13": (
        "This guide covers both screen sizes of the M3 Air. Either size has the same memory choices "
        "and listed bandwidth, which gives the same model-fit answers and writing-speed estimates. "
        "For AI, choose the memory before the screen size. For the rest of the day, pick the size "
        "that suits how you carry the laptop or use it without a monitor.",
        "If you're choosing among used models, the large-memory Air is the only Air in this pair "
        "to meet the Core and Vision floors. A listing with more disk space and less unified "
        "memory won't do the same job for those tiers.",
    ),
    "m3-imac": (
        "This guide is for the M3 iMac with a built-in display. Its memory choices match the M3 Air "
        "pair and the bandwidth is the same in our list. The iMac has active cooling, so the table "
        "only answers the part those numbers support. There is no iMac run here to compare with "
        "a fanless laptop during a long batch of prompts.",
        "The highest memory option on this iMac puts Core and Vision on the list at their floors. "
        "If you are buying an all-in-one for one of those tiers and want spare memory, the higher "
        "option on the M4 iMac is a comparison worth making.",
    ),
    "m3-pro-macbook-pro": (
        "The M3 Pro has an unusual split in the Mac list. The small configuration is above Quick's "
        "floor, yet below Core and Vision. The bigger configuration runs both of those models and "
        "gives them room above the floor. If you see a listing for an M3 MacBook Pro with a memory "
        "amount that's new to you, check that it says M3 Pro in About This Mac.",
        "Capacity and bandwidth can move in different directions between generations. The earlier "
        "M2 Pro has higher listed bandwidth, while its low memory option leaves less room for "
        "Quick. Use the capacity result for fit and the bandwidth estimate for speed.",
    ),
    "m3-max-macbook-pro": (
        "There is a range of bandwidths under the M3 Max name. This Mac catalog gives the range "
        "for the chip and does not map each memory size to a point in it. Ask a seller for the "
        "exact chip configuration if the high end of an estimate is part of your buying decision. "
        "The fit result still comes from the amount of unified memory.",
        "Every listed option clears the Core and Vision floors. If you came for Vision alone, "
        "the small memory option can start it. To add Plus, choose from the higher memory "
        "options and check the disk before you download.",
    ),
    "m4-macbook-pro-14": (
        "Check whether the chip field says M4 or M4 Pro. This page is for the base M4 in the "
        "smaller MacBook Pro, even though both laptops have Pro in the name. Its top memory "
        "choice gives Core and Vision more breathing room than their entry configuration. "
        "The estimates match those for the base M4 Air because both share the bandwidth in the catalog.",
        "If you want to move beyond the base M4, compare the M4 Pro by the memory you will "
        "actually buy. For Plus in a laptop from this generation, look at the M4 Max options.",
    ),
    "m4-imac": (
        "Choose this iMac if the built-in display is part of your desk setup. For the tier list "
        "it lines up with the M4 mini at the same memory amount. An iMac listing can include "
        "different CPU or GPU options by configuration. Our table uses Apple's bandwidth "
        "figure for the Mac, so it makes no extra speed claim for a listing with more cores.",
        "The middle memory option brings Core and Vision into reach. Look at the highest "
        "option when you want capacity above that floor and prefer to keep the iMac form.",
    ),
    "m4-mac-mini": (
        "For the base M4 mini, separate the monitor and storage choices from the memory "
        "decision. If you have a display already, compare a mini with the memory you want "
        "against the same capacity in an iMac. Their estimates and supported tiers are "
        "the same at matched memory. Spending more for a faster chip is a different decision "
        "from spending more to get room for a model.",
        "The M4 Pro mini is another desktop with a larger range of memory choices. Check that "
        "guide as soon as Plus becomes a requirement. The base M4 mini stops short of its floor.",
    ),
    "m4-pro-mac-mini": (
        "This is the M4 Pro mini. The base M4 mini has different memory choices and bandwidth, "
        "even though both listings can start with the same words. The Pro mini is the only "
        "machine in our M4 Pro group with a memory option for Plus. The shared options on "
        "the mini and laptop give the same tier fit and bandwidth estimates.",
        "For Core or Vision, look at the options above the base configuration if you expect "
        "other apps to share memory. Buy the top option for Plus only after you check "
        "that you can leave the required disk space free.",
    ),
    "m4-pro-macbook-pro": (
        "The M4 Pro laptop can start Core and Vision at either listed memory size. The larger "
        "choice helps if you need space above their floor for other apps, but it does not change "
        "the model tier list. There is a separate Core setup guide for the installation steps. "
        "Come back here when you want to see how that same laptop handles Quick, Vision or Lite.",
        "If Plus is the deciding tier, consider the mini with the same M4 Pro chip or the "
        "M4 Max laptop. A larger SSD in this M4 Pro laptop leaves that memory limit in place.",
    ),
    "m4-max-macbook-pro": (
        "M4 Max configurations span a range of bandwidths. The two ends in the speed column "
        "come from that range. They are useful brackets before you have the exact chip, "
        "and should not be read as a timed comparison of the memory choices. If you need "
        "a particular model, use the part of the table that matches the memory first.",
        "Core and Vision clear the floor on every option in our list. Plus changes the "
        "shopping list. Compare the memory on the machine in the listing to its floor, "
        "then add a separate check for disk space.",
    ),
    "m4-air-13": (
        "The smaller and larger M4 Air have the same memory options and bandwidth, so one "
        "guide covers both. A screen size can change how often you plug in a monitor. "
        "It does not affect which tiers make it through the memory check. The bandwidth "
        "math also assigns the same rate to either size. It does not cover sustained heat "
        "on these fanless laptops.",
        "For Nano or Lite, try the Air you own before shopping for more memory. To run Core "
        "and Vision, skip the lowest memory option. If Plus is on your list, compare a "
        "different Mac. The biggest Air in this pair still falls short.",
    ),
    "m4-ultra-mac-studio": (
        "Every M3 Ultra Studio in our catalog starts Plus. The buying choice here is whether "
        "you want its weights to fit fully in unified memory. The smallest option clears "
        "the tier floor and uses the SSD for experts. Both of the larger listed options "
        "can hold the weights. The table shows the bandwidth estimate for this chip, which "
        "does not time the difference between streaming and holding the weights in memory.",
        "If Plus is the reason for the purchase, give the disk figure its own check. Even "
        "a Studio with enough memory to hold the weights needs space for the model download.",
    ),
}

TIER_NOTES = {
    "nano": (
        "Nano is where I'd start on a Mac with the smallest amount of memory in the list. "
        "Try a short note you want to rewrite or a question about a paragraph. The point of the "
        "first run is to see whether it helps with the text you normally work on. If the answer "
        "falls short, try Lite on the same prompt where the Mac has enough memory for it. The "
        "table uses the minimum for Nano, so keep the Lite table handy if you expect to switch.",
        "If you just need Nano, check your current Mac before you shop. A larger memory option "
        "does not buy access to Nano when the smaller one can already start it. It can give "
        "other apps more room while your prompt runs. Compare the speeds on the Mac pages if "
        "you are choosing between machines with the same amount of memory.",
    ),
    "lite": (
        "Lite is an option when Nano leaves you wanting a different answer on a task. Try both on "
        "a bit of writing you already know well. That lets you judge the reply instead of deciding "
        "by download size. If the Mac falls below the floor for Lite, run Nano on it first. You can "
        "use the same prompt later to decide whether more memory is worth buying.",
        "Read the supported configuration in the table, especially for an earlier Air or mini. "
        "A used listing that gives the name of the machine but leaves out memory cannot tell you "
        "whether Lite will start. More drive space is useful if you want to keep both models "
        "downloaded. It will not move a lower-memory Mac over the floor.",
    ),
    "quick": (
        "Quick sits right on the floor of many Macs in this list. An exact match means the "
        "catalog allows that configuration, while the recorded model peak leaves little room "
        "for the rest of the system. Save your work and try a small prompt if this is the Mac "
        "you already have. If you often have a browser and editor open, compare the next "
        "memory choice for the same chip.",
        "Quick and Lite have different memory floors. If a prompt feels cramped on Quick, "
        "try Lite on the same Mac before changing hardware. The number for Quick on disk "
        "is a separate check. Keep enough drive space for the models you want to switch "
        "between, and use the Mac's memory figure to decide which ones will start.",
    ),
    "compact": (
        "Core is the tier to try here when your job is text, such as asking about a small piece "
        "of code. The memory floor is the same as Vision's. If you plan to try both, one memory "
        "check covers them, while each model has its own download size. Look up the Mac you own "
        "first, because the same name can appear with an option below the floor and another option "
        "that reaches it.",
        "On a Mac right at the floor, start with a small task while your regular apps are open. "
        "If the machine feels pressed for memory, shorten the input or try a smaller tier on "
        "the same task. When shopping, look for a configuration above Core's floor if leaving "
        "those apps open matters more to you than the smallest upfront purchase.",
    ),
    "vision38": (
        "If you want to ask about an image, start by checking whether Vision fits in the memory "
        "the Mac actually has. Then put aside the disk space for the Vision download. A supported "
        "Mac with little free space could pass the first check and fail the second. Use a file "
        "close to the ones you work with to see how the reply fits your needs.",
        "Core requires the same amount of unified memory, but picking Core for a text task is "
        "a separate choice. The peak figures for Core and Vision came from runs, so a large "
        "input or other apps can change the memory picture. If you will be buying a Mac mainly "
        "for image work, read the options above the minimum for that model first.",
    ),
    "plus": (
        "Plus has two hardware checks before you start. It needs enough unified memory to meet "
        "the catalog floor and enough free disk space to store the model. The reported peak "
        "is from a run. It does not replace the floor on a listing, because the app is streaming "
        "model experts from the SSD at these smaller capacities. If you have the supported memory "
        "but a nearly full drive, fix that before you start a download.",
        "Most eligible Macs use the SSD for some of the model. If you specifically want all "
        "the weights in memory, look for the Studio configurations called out in the table. "
        "For a laptop that meets the floor, try Core on the task as well. Compare the answers "
        "and how long you wait before deciding which model to keep on disk.",
    ),
}

CHIP_NOTES = {
    "Apple M1": (
        "Look for base M1 in the chip field. A MacBook Pro can have the base M1, while M1 Pro, Max and Ultra "
        "are separate chips. The Air, Pro, mini and iMac here have identical memory steps and listed bandwidth. "
        "Choose between the laptop and desktop setups on their own merits. For an AI model to fit, what matters "
        "within this set is which memory option the seller lists.",
        "The Air has no fan. Other machines here use active cooling, a distinction the bandwidth estimate leaves "
        "out. If you need a timed result for a long job on an M1, the table cannot rank one enclosure above another. "
        "If you are buying used and want to ask about screenshots, check the M1 Pro laptop's higher memory option "
        "or the M1 Max laptop. Both open Vision. If the job is writing a caption from notes you typed yourself, "
        "try Nano on your base M1 before buying another Mac.",
    ),
    "Apple M2": (
        "The M2 name shows up on a fanless Air, an actively cooled MacBook Pro and a desktop mini. All three span "
        "the same memory steps in this list. If the mini fits your desk, the numbers here won't push you into "
        "buying a laptop just to get another tier. If you want a laptop, check the memory before you decide between "
        "the Air and the Pro.",
        "Compare anything called M2 Pro separately. The base M2 tops out at the entry memory for Core and "
        "Vision. There is no listed base M2 Mac here with capacity above that floor. When comparing the top "
        "M2 Air with an M2 Pro laptop for image work, look only at listings that qualify for Vision. The "
        "smaller M2 Pro laptop option misses that floor. The higher configuration in the M2 Pro guide clears it.",
    ),
    "Apple M3": (
        "For a base M3, the two Air sizes and the iMac share the same memory and speed choices in this list. "
        "The iMac has its own display at the desk. With the Air, screen size and portability are a separate "
        "buying decision. In either case, ask for the chip and memory shown by the Mac itself, especially on used listings.",
        "Core and Vision sit at the floor on the largest base M3 configuration. Read the M3 Pro MacBook Pro "
        "guide if you want a model in this generation with more room while you use one of those tiers. "
        "If you already own a base M2 with the same amount of memory, compare its guide before replacing it. "
        "The bandwidth rule gives the same writing rate to both base chips. Using the newer name alone would "
        "suggest an improvement this method does not measure.",
    ),
    "Apple M4": (
        "A mini, an iMac and several laptops all use this chip. If the Mac goes on a desk, compare the iMac's "
        "built-in display with the setup you already have for a mini. In laptops, choose the Air or the Pro "
        "by form and cooling once you've checked the memory. The model fit results match across the base M4 hardware.",
        "There is no Plus-capable memory option among these base M4 entries. If Plus is part of the job, "
        "the next desktop to check is the M4 Pro mini. The base M4 may already cover the other models you use.",
    ),
    "Apple M4 Pro": (
        "The Pro chip gives the same bandwidth estimate in the Mac mini and MacBook Pro. They have the same "
        "tier options at the memory sizes both machines share. The difference that matters to Plus is an extra "
        "memory choice on the mini. Ask for that specific configuration if you want to use Plus at a desk.",
        "For a laptop that needs Plus, compare the M4 Max instead. For Vision or Core alone, the laptop on "
        "this page can do the job. Decide how much headroom you want above their common floor before you buy.",
    ),
}

RAM_NOTES = {
    32: (
        "This size is useful if the choice is between a Mac that just reaches the Core and Vision floor and "
        "one with more room for an editor or browser. Both tiers fit as far as the memory table is concerned. "
        "Buying more memory here will not add Plus until you reach its separate floor.",
        "This capacity also turns up in very different Macs. The older M1 Max laptop and a newer base M4 "
        "can both have this memory. Pick the Mac you are looking at in the results below. Equal memory "
        "makes the tier list equal, while their bandwidth numbers can give very different estimates.",
    ),
    36: (
        "This capacity appears on MacBook Pro listings with different chips. An M3 Pro and an M3 Max can "
        "have the same amount of unified memory. Choose between them by the rest of the listing, including "
        "chip bandwidth and your other work. The AI tier list is the same for all the MacBook Pros with "
        "this amount of memory, including the M4 Max.",
        "To answer a seller's question about whether this capacity will handle Plus, the answer is simple. "
        "It still falls short of the Plus floor. If you are buying one of these laptops for Core or for "
        "Vision, all the configurations below clear both floors. Compare their rates on the individual Mac guides.",
    ),
    48: (
        "This memory size gives Core and Vision room beyond their floor. It is a useful comparison if "
        "your choice of Mac is a Pro laptop or a mini for the desk. You can decide which form you "
        "want without changing that part of the fit answer.",
        "The Plus decision is different. This amount falls short. Some of the Macs below come with "
        "a higher memory option that reaches the Plus floor, while the M4 Pro laptop does not. "
        "The next-choice column shows which listings to look for. If that tier isn't part of your "
        "plan, compare the speed estimates for the tiers you will actually use.",
    ),
    64: (
        "This is the first capacity in the Mac list that reaches the Plus floor. It changes the "
        "tier list, but you still need to plan for the large Plus files. The app reads experts "
        "from the SSD at this capacity. The table keeps the drive size separate so you can "
        "check a used Mac's storage before buying it for this tier.",
        "Compare the M1 Ultra measurement with the other Mac pages only as a starting point. "
        "The rate on the other machines comes from their memory bandwidth, while a Plus run "
        "also depends on the drive. The Plus setup guide shows what the streaming approach does on a Mac Studio.",
    ),
    96: (
        "This memory size is a way to leave space above the Plus floor. It appears on both "
        "Max laptops and an Ultra desktop in the catalog. If you need to take the machine "
        "with you, start with the laptops in the table. If you have a desk setup already, "
        "also check the Studio's other options before deciding what to buy.",
        "At this capacity Plus still uses the SSD for experts. The M3 Ultra Studio has "
        "larger choices if you want its weights to sit fully in memory. If all you need "
        "is Core or Vision, use the room above their floors as part of your decision "
        "and compare the available prices yourself.",
    ),
    128: (
        "This memory size is listed on both Studio desktops and Max laptops. It lets you "
        "start all of the Outlier tiers in this list. When comparing a Studio with a "
        "laptop, look for the exact chip in the listing. The capacity gives the same "
        "fit results, but the bandwidth differs and so does the projection.",
        "The main point for a Plus buyer is that the model files still exceed this "
        "capacity. The SSD is still part of running the model. Buying this amount can "
        "make sense for space above the floor, while the Studio options in the "
        "fully-in-memory guide answer the other Plus buying question.",
    ),
    256: (
        "This is the first configuration in this Mac list that the checker marks as "
        "able to hold Plus's weights fully in memory. Earlier Plus-capable options "
        "can start the model through SSD streaming. If you are shopping around that "
        "distinction, check the exact Studio chip and memory amount rather than "
        "assuming any Ultra label is enough.",
        "The largest memory option on this Studio also holds the same weights and "
        "adds no new tier in the catalog. Choose it if you need the room for other "
        "work. For the Outlier tier list alone, the configuration on this page "
        "is the first one that passes the full-weight check. There is still a disk "
        "download to plan for before you can use the model. Base your choice on "
        "the memory behavior you need. A lower-memory Studio can already use "
        "Plus through streaming. The Nano estimate below helps compare the chip "
        "with other Macs on a small model. It cannot tell you how much faster "
        "Plus will write when it no longer needs to stream its experts.",
    ),
}


BUYING_CHECKS = {
    "m1-macbook-air": (
        "If this Air is a spare laptop, test the kind of prompt you would use away from your desk. A long "
        "reply can keep the machine busy after you know enough to get back to work. Try a shorter question "
        "before judging Nano by its rate. If you are checking the larger Air for Quick, run the same prompt "
        "with Lite too. Quick sits at its floor on that machine."
    ),
    "m1-macbook-pro-13": (
        "If most of your work is in an editor, try a small code question with just the file you need. Leaving "
        "a whole project in the prompt takes part of the space shared with the editor. On this Pro, the next "
        "step above the small-memory model can start Lite. Compare its reply with Quick at the upper "
        "configuration before you buy a different Mac to run a larger tier."
    ),
    "m1-mac-mini": (
        "When the mini doubles as your main desk machine, leave your usual apps open for the first test. "
        "A short reply in Nano lets you check whether the chat and the rest of the desktop feel usable "
        "together. The mini's higher memory choice meets Quick's floor exactly. If you expect bigger "
        "prompts on a mini, look at the base M4 options before settling on a used M1."
    ),
    "m1-imac": (
        "If you already do photo work on the iMac, check whether your AI task needs image input at all. "
        "Nano or Lite can help with text such as filenames or a draft caption. Giving the model the "
        "image itself calls for Vision, which needs more memory than either M1 iMac choice. See the "
        "M4 iMac guide to keep the all-in-one setup and add that option."
    ),
    "m1-pro-macbook-pro": (
        "If the Mac will be your main laptop, decide which app you'll keep open while you chat. "
        "The larger M1 Pro configuration moves above the floor for Core and Vision. The smaller one "
        "has much less room for a task that reaches Quick's recorded peak. Start with Lite if you "
        "want to give your editor and the AI some space on a machine you already own."
    ),
    "m1-max-macbook-pro": (
        "If you are weighing this laptop against the M1 Ultra Studio for use mostly at a desk, check "
        "whether you need the battery and built-in display. They can both reach the Plus floor at a "
        "matching memory size, and the Studio has more listed bandwidth. Its rate came from a timed "
        "run. The laptop's rate is a projection, and it leaves out how the drive handles Plus."
    ),
    "m2-macbook-air": (
        "Think about what you need to do while away from a desk. If you want to chat about a short "
        "document, test Nano on that document on the Air you have. To ask about an image with Vision, "
        "you need the highest memory choice in the table. On a used M2 Air, ask which configuration "
        "you are getting before treating a bigger SSD as a reason to buy."
    ),
    "m2-macbook-pro-13": (
        "Owners of the smaller Pro who keep their normal apps open can start at Nano and use a prompt "
        "from a real workday. On the upper configurations, make the same test with Lite and Quick. "
        "If you are shopping specifically for Vision, verify the top memory choice on this model or "
        "compare the larger option in the M2 Pro chip guide. An asking price alone won't identify either machine."
    ),
    "m2-mac-mini": (
        "If this mini is replacing an M1 mini, compare the exact configurations. At matched memory, "
        "the M2 carries a higher bandwidth estimate, but it starts the same tiers. The top M2 option "
        "adds Core and Vision when compared with the top M1 mini. For a buyer who will keep the same "
        "monitor and desk, that is the model-access difference to check."
    ),
    "m2-pro-macbook-pro": (
        "If the alternative is an M3 Pro laptop, compare the memory and the chip together. Its "
        "smaller option has room above Quick's floor, and its bandwidth is lower in the catalog. "
        "Keep Core or Vision in mind if that is why you are buying the Mac. Both laptops need "
        "their larger option to reach those models."
    ),
    "m2-max-macbook-pro": (
        "The largest M2 Max configuration can help if this is also the machine you use for projects "
        "that keep a lot of files open. Every Plus-capable M2 Max here still streams from the drive. "
        "If your reason for moving up is purely to avoid streaming, check the full-memory Plus "
        "guide. The laptop's extra memory does not reach that threshold."
    ),
    "m3-macbook-air-13": (
        "When comparing two used Air listings, give the model you expect to run priority over "
        "extras in the listing. The smaller-memory Air can still help draft an email with Nano. "
        "If you want to try text and pictures with Core and Vision, both sizes of Air need "
        "their top memory option. There is no speed advantage for the larger display in this method."
    ),
    "m3-imac": (
        "If you are changing from an M1 iMac, look at what actually changes for your job. "
        "The small memory option on either one starts Nano. The M3 iMac can reach Core and "
        "Vision in its top configuration. That is the change to shop for if you want a local "
        "chat tool for screenshots alongside your regular desktop work."
    ),
    "m4-macbook-pro-14": (
        "Use the memory table if you are buying the Pro for occasional code questions. With the "
        "lowest option, try Lite first if you are leaving open a large project. When you plan "
        "to use Core regularly, the top base M4 configuration gives room above the tier's "
        "entry point. You do not need the M4 Pro chip simply to qualify for Core."
    ),
    "m4-imac": (
        "For someone moving from an M3 iMac, the useful option is the one above the Core and "
        "Vision floor. You can open the same model on the highest M3 iMac, but on the M4 "
        "you can buy room above that floor and keep the built-in screen. If the iMac will "
        "stay at a shared desk, try starting Vision with a single image while the apps "
        "you normally use are open. The estimated rate won't tell you how much memory those apps take."
    ),
    "m4-mac-mini": (
        "Reusing a display can leave you choosing between more memory in the base mini and "
        "a mini with the Pro chip. This table shows what the larger base model buys for local AI. "
        "It leaves space above the Vision and Core floor. Step up to the Pro for more bandwidth "
        "or to reach the Plus memory option. If you are buying for Plus, add the download size "
        "to your disk budget before you compare mini listings."
    ),
    "m4-air-13": (
        "For a writer choosing an Air, check your current workflow before you buy the "
        "largest memory option. Run a short draft through Nano and Lite if both fit on "
        "your Mac. Pay for more memory if you need the tier it opens or some extra room "
        "alongside other apps. A larger screen alone won't make a longer chat fit."
    ),
}
