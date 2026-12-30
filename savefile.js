/* Pywel Codex on the web: reads a Crimson Desert save.save in the browser (GeForce NOW, a Mac, a phone…).
   The file never leaves the device. Ported from save/reader.py, save/progress.py and compute.py: a change
   there belongs here too (tests/test_savefile.py compares both). */
'use strict';

/* the lid of each kind of chest, kept once it is opened; the same list as LIDS in save/progress.py */
const LIDS = new Set([1000426,1000427,1000428,1000429,1001821,1001822,1001895,1001947,1001970,1001987,1005282,1008984,1010165,1012374,1012487,1013338,1013708,1014017,16050001,16050005,16050006,16050007,16050035,16070008,16070009,16070010,16070011,16070012,16070013,16070014,16070015,16070016,16070017,16070018,16070019,16070021,16070022,16070024,16070025,16070026,16070028,16070029,16070031,16070035,16070036,16070037,16070038,16070039,16070040,16070041,16070042,16070043]);
/* grottos without a chest of our list, and what in the save shows the player was there; the same tables as save/grotto_ids.py */
const VEINS = {"02_kwe_abyss_cave_03": "Vein_Minerals_North_Gold_Levelindex_03", "04_aka_abyss_cave_07": "Vein_Minerals_South_Gold_Levelindex_01"};
const MINES = {
  "02_kwe_abyss_cave_01": "02633e57c60f74563ce01b59 04fa4657c60f74563ce01b59 0bb798b54b0f18c04da8a733 115f3e57c60f74563ce01b59 11603e57c60f74563ce01b59 12566953c60f74563ce01b59 1c613e57c60f74563ce01b59 25623e57c60f74563ce01b59 3e603e57c60f74563ce01b59 43587255c60f74563ce01b59 48613e57c60f74563ce01b59 51623e57c60f74563ce01b59 54558853c60f74563ce01b59 5c5f3e57c60f74563ce01b59 6a603e57c60f74563ce01b59 74613e57c60f74563ce01b59 7d623e57c60f74563ce01b59 8a5f3e57c60f74563ce01b59 8f62ae96421174563c6a6ead 97603e57c60f74563ce01b59 a0613e57c60f74563ce01b59 a0aae753c60f74563ce01b59 a9067c5ec60f74563ce01b59 aa623e57c60f74563ce01b59 b1aa3e58c60f74563ce01b59 b3961f19c80f74563ce01b59 b85f3e57c60f74563ce01b59 bfc51319c80f74563ce01b59 c4603e57c60f74563ce01b59 c67a13f6681074563c6a6ead cc613e57c60f74563ce01b59 d6623e57c60f74563ce01b59 e278f0a1be0e74563c6a6ead e55f3e57c60f74563ce01b59 f0603e57c60f74563ce01b59 f8613e57c60f74563ce01b59",
  "02_kwe_cave_0071": "1341afd9be0e74563ce01b59 189631dbbe0e74563ce01b59 1b0f3c61be0e74563ce01b59 2cc1a18bbe0e74563ce01b59 4ee72c95be0e74563ce01b59 5d320c91be0e74563ce01b59 6420ec5fbe0e74563ce01b59 6cbd277fbe0e74563ce01b59 717965e0681074563c6a6ead 725fb0d5be0e74563ce01b59 7678dbd9be0e74563ce01b59 79c56f65be0e74563ce01b59 7cf76fdebe0e74563ce01b59 95b14f89be0e74563ce01b59 a90413d7be0e74563ce01b59 ebca268fbe0e74563ce01b59 f1a78d96be0e74563ce01b59 f30fc35fbe0e74563ce01b59 f5699174be0e74563ce01b59 f795d560be0e74563ce01b59",
  "04_aka_abyss_cave_0004": "144f42e1c70f74563ce01b59 19b3409d120f74563ce01b59 27a660a2120f74563ce01b59 3712379d120f74563ce01b59 43a65dab120f74563ce01b59 4ce59965c80f74563ce01b59 5bd84918db0e74563c6a6f71 61fa2b17c80f74563ce01b59 6bb3fef1681074563c6a6ead 7f034ce1c70f74563ce01b59 88a02213db0e74563c6a6f71 938450e1c70f74563ce01b59 bedb001cdb0e74563c6a6f71 bf738889120f74563ce01b59 ca01bc8d120f74563ce01b59 ca11ae65c80f74563ce01b59 d3ddc398120f74563ce01b59 e1f9ef9b120f74563ce01b59 e271d614db0e74563c6a6f71 f293bec3120f74563ce01b59",
  "04_aka_abyss_cave_09": "11bb88a4be0f18c04da8a66c 1900d2d8bf0f18c04da8a66c 1ba746aabe0f18c04da8a66c 20330d1bc80f74563ce01b59 30b988a4be0f18c04da8a66c 3167eef56810d85ed38e49eb 36ba88a4be0f18c04da8a66c 51bc88a4be0f18c04da8a66c 66eaaab0980ed85ed3de8d44 684447ac4d0f18c04da8a733 7cbb88a4be0f18c04da8a66c 947e4c9b421174563c6a6ead 998998f3c70f74563ce01b59 9c099116c80f74563ce01b59 a2ba88a4be0f18c04da8a66c af7dc9d7bf0f18c04da8a66c b0938df3c70f74563ce01b59 bb257ef3c70f74563ce01b59 c9b988a4be0f18c04da8a66c d68c8416c80f74563ce01b59 da9da46dc80f74563ce01b59 dad393538a0ed85ed3dbeede e7bb88a4be0f18c04da8a66c f5ccd099421174563c6a6ead fa5c31f3c70f74563ce01b59",
  "04_aka_del_cave_0036": "00a374eabc0e74563c343d64 044859e9bc0e74563c343d64 1e8a0ccfe10fd85ed3de8d44 1fc116cde10fd85ed3de8d44 3fabfda4bc0e74563c343d64 52246ecde10fd85ed3de8d44 5543a718be0e74563c343d64 59ed7647be0e74563c343d64 94565d08bd0e74563c343d64 aa07f746be0e74563c343d64 b5c86dabbc0e74563c343d64 c1c87aef6810d85ed38e49eb cb2fc3d8bc0e74563c343d64 d4beb542be0e74563c343d64 d7348bcde10fd85ed3de8d44 da41a744be0e74563c343d64 e2d96946be0e74563c343d64 e3659d43be0e74563c343d64 e75f581c6910d85ed38e49eb efebb6cce10fd85ed3de8d44 f58c9c47be0e74563c343d64",
  "04_aka_dem_cave_0060": "162654cb661074563ce01b59 35a36fd2bc0ed85ed3dbeede 35dd20d5bc0ed85ed3dbeede 3c1eadfc6b12d85ed3de8d44 8eb5bed5bc0ed85ed3dbeede ad5e68fc6b12d85ed3de8d44 b8738fd5bc0ed85ed3dbeede c29181cd661074563ce01b59",
  "04_aka_her_cave_0015": "01866481110f74563ce01b59 02047471120f74563ce01b59 0279047a110f74563ce01b59 1a96d742630f18c04da8a733 2008a3f94a0f18c04da8a733 224cb042630f18c04da8a733 300ed278110f74563ce01b59 342caf7a110f74563ce01b59 37c183f94a0f18c04da8a733 3f866481110f74563ce01b59 40842560110f74563ce01b59 43c2a8af4b0f18c04da8a733 4d5d2071120f74563ce01b59 56d167f94a0f18c04da8a733 5bf0fd1bdf0ed85ed38e49eb 62c73471120f74563ce01b59 66866481110f74563ce01b59 6a73ed71120f74563ce01b59 6fb71679110f74563ce01b59 74397a42630f18c04da8a733 7974d179110f74563ce01b59 80406342630f18c04da8a733 88e94972120f74563ce01b59 8b866481110f74563ce01b59 8db046f06810d85ed38e49eb af866481110f74563ce01b59 b20e6217df0ed85ed38e49eb b4e0aa1bdf0ed85ed38e49eb b6f11f72120f74563ce01b59 cd77667a110f74563ce01b59 d274a55f110f74563ce01b59 d2866481110f74563ce01b59 d51e2badbb1374563c6a6ead e3440f74120f74563ce01b59 e3c84c7a110f74563ce01b59 e4e1f37c110f74563ce01b59 ee112255421174563c6a6ead efd9967e110f74563ce01b59 f6866481110f74563ce01b59",
  "04_aka_her_cave_0021": "10eb25dfdd0c74563c6a6f71 1c07e8f2681074563c6a6ead 2299bc147a0ed85ed3de8d44 271f631a7a0ed85ed3de8d44 27e14b1a7a0ed85ed3de8d44 3eeddce6c50cd85ed3d365a9 58dab76f9e0ed85ed3de8d44 70ea583e860ed85ed3de8d44 743f994c820ed85ed3de8d44 a93edc197a0ed85ed3de8d44 b31ede66421174563c6a6ead b97af94c820ed85ed3de8d44 d97256fb790ed85ed3de8d44",
};
const LOOT = ["04_aka_abyss_cave_01", "04_aka_dem_cave_0016", "04_aka_dem_cave_0065", "04_aka_shield_cave_0085", "cd_waterfall_cave_0008"], BARS = new Set([1000712, 1010321, 1010322, 1010323, 1010324, 1010325]);
/* the id of each Abyss Nexus in the game's level files; the same table as save/nexus_ids.py */
const NEXUS_ID = {"abyssruins_cd_0001":"f55593a82f0fd85ed3de8d44","abyssruins_cd_0001_dlc01":"7fffa58b691374563c6a6f71","abyssruins_cd_0002":"1f3063212d0fd85ed3de8d44","abyssruins_cd_0002_dlc01":"2616c380691374563c6a6f71","abyssruins_cd_0003":"2361343d2d0fd85ed3de8d44","abyssruins_cd_0003_dlc01":"d2d6de7e691374563c6a6f71","abyssruins_cd_0004":"8c1a55502f0fd85ed3de8d44","abyssruins_cd_0004_dlc01":"b3b6bc7d691374563c6a6f71","abyssruins_cd_0005":"701b7ea32f0fd85ed3de8d44","abyssruins_cd_0005_dlc01":"bf8f5a7b691374563c6a6f71","abyssruins_cd_0006":"0fecd2152f0fd85ed3de8d44","abyssruins_cd_0006_dlc01":"7907fb378b1330560fa0f1b6","abyssruins_cd_0007":"c2de3b842d0fd85ed3de8d44","abyssruins_cd_0007_dlc01":"b20ca38a931374563c6a6f71","abyssruins_cd_0008":"5bae78a22f0fd85ed3de8d44","abyssruins_cd_0009":"a46e08a22f0fd85ed3de8d44","abyssruins_cd_0010":"207c3495721110ffe0628079","abyssruins_cd_0011":"d3811fc5950fd85ed3de8d44","abyssruins_cd_0012":"75a887d2950fd85ed3de8d44","abyssruins_cd_0013":"627e2b02a20fd85ed3dbeede","abyssruins_cd_0014":"f7fc4a04a20fd85ed3dbeede","abyssruins_cd_0015":"fcfc4a04a20fd85ed3dbeede","abyssruins_cd_0016":"6339c7bfd60fd85ed3dbeede","abyssruins_cd_0017":"b2967ca3d70fd85ed3de8d44","abyssruins_cd_0018":"138666a4d70fd85ed3de8d44","abyssruins_cd_0019":"1b84c4bbd60fd85ed3dbeede","abyssruins_cd_0020":"f3500fbbd60fd85ed3dbeede","abyssruins_cd_0021":"4605aab9d60fd85ed3dbeede","abyssruins_cd_0022":"b6a282b5d60fd85ed3dbeede","abyssruins_cd_0023":"3f3dcfb4d60fd85ed3dbeede","abyssruins_cd_0024":"c1b1dab3d60fd85ed3dbeede","abyssruins_cd_0025":"5cbf3bb2d60fd85ed3dbeede","abyssruins_cd_0026":"76a79dafd60fd85ed3dbeede","abyssruins_cd_0027":"0e863eacd60fd85ed3dbeede","abyssruins_cd_0028":"6317eaadd60fd85ed3dbeede","abyssruins_cd_0029":"2b53b5aed60fd85ed3dbeede","abyssruins_cd_0030":"d93815a0410f74563cfa2ba9","abyssruins_cd_0031":"915ec1de661174563c6a6ead","abyssruins_cd_0032":"271c387b681110ffe0628079","abyssruins_cd_0033":"923c6872741110ffe0628079","abyssruins_cd_0034":"a45c8a72d611d85ed3dbeede","abyssruins_cd_0035":"082b9c64d61110ffe0843b48","abyssruins_cd_0036":"5329e561d61110ffe0843b48","abyssruins_cd_0037":"e9af0b63d61110ffe0843b48","abyssruins_cd_0038":"a2a0dd62d61110ffe0c571f3","abyssruins_cd_0039":"d26c8467d61110ffe0c571f3","abyssruins_cd_0040":"8ad46873d611d85ed3de8d44","abyssruins_cd_0041":"3f67f16fd61110ffe0843b48","abyssruins_cd_0042":"ca508971d61110ffe0843b48","abyssruins_cd_0044":"5d29a17ad61110ffe0843b48","abyssruins_del_0001":"b775f79a2f0fd85ed3de8d44","abyssruins_del_0002":"f756579b2f0fd85ed3de8d44","abyssruins_del_0003":"1278a59b2f0fd85ed3de8d44","abyssruins_del_0004":"e4ba2c9c2f0fd85ed3de8d44","abyssruins_del_0005":"ba8b7e9c2f0fd85ed3de8d44","abyssruins_del_0006":"d8cf6a7ba10fd85ed3dbeede","abyssruins_del_0007":"3453c57ba10fd85ed3dbeede","abyssruins_del_0008":"61e9d07ca10fd85ed3dbeede","abyssruins_del_0009":"67e9d07ca10fd85ed3dbeede","abyssruins_del_0010":"542c497da10fd85ed3dbeede","abyssruins_del_0011":"97c9e67da10fd85ed3dbeede","abyssruins_del_0012":"29419dbed60fd85ed3de8d44","abyssruins_del_0013":"576101c6d60fd85ed3de8d44","abyssruins_del_0014":"728315c8d60fd85ed3de8d44","abyssruins_del_0015":"72d085c9d60fd85ed3de8d44","abyssruins_del_0016":"c7b1a0cbd60fd85ed3de8d44","abyssruins_del_0017":"1e4dee80d70fd85ed3de8d44","abyssruins_del_0018":"d71a1f91721110ffe0628079","abyssruins_del_0019":"1ddabae3661174563c6a6ead","abyssruins_del_0020":"54c46876d611d85ed3dbeede","abyssruins_del_0021":"bbbd8578d611d85ed3dbeede","abyssruins_del_0022":"dc36ae7ad611d85ed3dbeede","abyssruins_del_0023":"c418b166d61110ffe0843b48","abyssruins_del_0024":"10238665d61110ffe0843b48","abyssruins_del_0025":"54f1399ed61110ffe0843b48","abyssruins_del_0026":"a11e379fd61110ffe0843b48","abyssruins_del_0027":"d0890f79d61110ffe0c571f3","abyssruins_del_0028":"1299b57bd61110ffe0c571f3","abyssruins_del_0029":"3a407080d61110ffe0c571f3","abyssruins_del_0030":"46120783d61110ffe0c571f3","abyssruins_del_0031":"20c5aa89d61110ffe0c571f3","abyssruins_del_0032":"2d19018dd61110ffe0c571f3","abyssruins_del_0033":"b0f7858fd61110ffe0c571f3","abyssruins_del_0034":"13ac9592d61110ffe0c571f3","abyssruins_del_0035":"235fa795d61110ffe0c571f3","abyssruins_del_0036":"a343328cd611d85ed3dbeede","abyssruins_dem_0001":"b79f8d972f0fd85ed3de8d44","abyssruins_dem_0002":"adcc22982f0fd85ed3de8d44","abyssruins_dem_0003":"d9f091982f0fd85ed3de8d44","abyssruins_dem_0004":"b5ea0e9a2f0fd85ed3de8d44","abyssruins_dem_0005":"ae1b699a2f0fd85ed3de8d44","abyssruins_dem_0006":"fa0fe12d910fd85ed3de8d44","abyssruins_dem_0007":"df505977a10fd85ed3dbeede","abyssruins_dem_0008":"7197b777a10fd85ed3dbeede","abyssruins_dem_0009":"75b52e78a10fd85ed3dbeede","abyssruins_dem_0010":"7af6e278a10fd85ed3dbeede","abyssruins_dem_0011":"d8864d79a10fd85ed3dbeede","abyssruins_dem_0012":"ffc9c1b5d60fd85ed3de8d44","abyssruins_dem_0013":"392774b7d60fd85ed3de8d44","abyssruins_dem_0014":"b65552b8d60fd85ed3de8d44","abyssruins_dem_0015":"23f75fb9d60fd85ed3de8d44","abyssruins_dem_0016":"a74e3dbcd60fd85ed3de8d44","abyssruins_dem_0017":"80e821bdd60fd85ed3de8d44","abyssruins_dem_0018":"be9ba87e721110ffe0628079","abyssruins_dem_0019":"b5dffbea661174563c6a6ead","abyssruins_dem_0020":"731288f0661174563c6a6ead","abyssruins_dem_0021":"a3592a88681110ffe0628079","abyssruins_dem_0022":"37a25be07411d85ed3de8d44","abyssruins_dem_0023":"d5710158d611d85ed3dbeede","abyssruins_dem_0024":"403e1269d611d85ed3dbeede","abyssruins_dem_0025":"94aacf6bd611d85ed3dbeede","abyssruins_dem_0026":"a6a7c86cd611d85ed3dbeede","abyssruins_dem_0027":"0d867c6ed611d85ed3dbeede","abyssruins_dem_0028":"d22a4f70d611d85ed3dbeede","abyssruins_dem_0029":"614a8674d611d85ed3dbeede","abyssruins_dem_0030":"566bb27ed611d85ed3dbeede","abyssruins_dem_0031":"9863f98bd61174563cc0fd43","abyssruins_dem_0032":"b3ccba8ed61174563cc0fd43","abyssruins_dem_0034":"a4e12498d61110ffe0c571f3","abyssruins_dem_0035":"09b53266d61174563cc0fd43","abyssruins_dem_0036":"40490777d61174563cc0fd43","abyssruins_dem_0037":"f543217cd61174563cc0fd43","abyssruins_dem_0038":"c1504184d61110ffe0843b48","abyssruins_dem_0039":"bd0d996ad61110ffe0c571f3","abyssruins_dem_0040":"434ef96ed61110ffe0c571f3","abyssruins_dem_0041":"8e428171d61110ffe0c571f3","abyssruins_dem_0042":"69904674d61110ffe0c571f3","abyssruins_dem_0043":"8782dc74d611d85ed3de8d44","abyssruins_dem_0044":"17c66c69d611d85ed3de8d44","abyssruins_dem_0045":"5f62a488d611d85ed3dbeede","abyssruins_dem_0048":"6a89f28ad611d85ed3dbeede","abyssruins_her_0001":"34c121972f0fd85ed3de8d44","abyssruins_her_0002":"3e51128f2f0fd85ed3de8d44","abyssruins_her_0003":"56aeac902f0fd85ed3de8d44","abyssruins_her_0004":"d43509962f0fd85ed3de8d44","abyssruins_her_0005":"29ec9b962f0fd85ed3de8d44","abyssruins_her_0006":"f8652a1a960fd85ed3de8d44","abyssruins_her_0007":"3fec1449a10fd85ed3dbeede","abyssruins_her_0008":"0e438e4aa10fd85ed3dbeede","abyssruins_her_0009":"727f874ba10fd85ed3dbeede","abyssruins_her_0011":"36452f51a10fd85ed3dbeede","abyssruins_her_0012":"bceba851a10fd85ed3dbeede","abyssruins_her_0013":"402f2b41a20fd85ed3dbeede","abyssruins_her_0014":"59ed1ea8d60fd85ed3de8d44","abyssruins_her_0015":"6aaef2abd60fd85ed3de8d44","abyssruins_her_0016":"dd82e8add60fd85ed3de8d44","abyssruins_her_0017":"e57188afd60fd85ed3de8d44","abyssruins_her_0018":"ae7125b2d60fd85ed3de8d44","abyssruins_her_0019":"df9fd7b3d60fd85ed3de8d44","abyssruins_her_0020":"4c02fafc5f1174563ce01b59","abyssruins_her_0021":"be838ae1661110ffe0628079","abyssruins_her_0022":"eb3227f7661174563c6a6ead","abyssruins_her_0023":"8817c7f1661110ffe0628079","abyssruins_her_0024":"7205b9f6661110ffe0628079","abyssruins_her_0025":"4e4e258cd11110ffe0628079","abyssruins_her_0026":"1e9e9449d511d85ed3de8d44","abyssruins_her_0027":"fd19a64ed611d85ed3dbeede","abyssruins_her_0028":"ec14a450d611d85ed3dbeede","abyssruins_her_0029":"4eb1b351d611d85ed3dbeede","abyssruins_her_0030":"b1a47452d611d85ed3dbeede","abyssruins_her_0031":"6f249855d611d85ed3dbeede","abyssruins_her_0032":"11fe3a59d611d85ed3dbeede","abyssruins_her_0033":"0a466562d611d85ed3dbeede","abyssruins_her_0034":"5bb4148ad61174563cc0fd43","abyssruins_her_0035":"09138195d611d85ed3dbeede","abyssruins_her_0036":"ec52b490d611d85ed3dbeede","abyssruins_her_0037":"cc5a8a98d61174563cc0fd43","abyssruins_her_0038":"41fea698d611d85ed3de8d44","abyssruins_her_0039":"7b7b6262d61174563cc0fd43","abyssruins_her_0040":"9e6b5963d61174563cc0fd43","abyssruins_her_0041":"1ad06864d61174563cc0fd43","abyssruins_her_0042":"eb28826ed61174563cc0fd43","abyssruins_her_0043":"17291073d61174563cc0fd43","abyssruins_her_0044":"d2b01083d61110ffe0843b48","abyssruins_her_0046":"cc8cf391d611d85ed3de8d44","abyssruins_her_0047":"c8ee3690d611d85ed3de8d44","abyssruins_her_0048":"57a1438ed611d85ed3de8d44","abyssruins_her_0049":"2768e38bd611d85ed3de8d44","abyssruins_her_0050":"3f1f3f86d611d85ed3de8d44","abyssruins_her_0051":"73ad0680d611d85ed3de8d44","abyssruins_her_0052":"1cbe187ad611d85ed3de8d44","abyssruins_kwe_0001":"458ae49c2f0fd85ed3de8d44","abyssruins_kwe_0002":"d1c33b9d2f0fd85ed3de8d44","abyssruins_kwe_0003":"0697fc9e2f0fd85ed3de8d44","abyssruins_kwe_0004":"7b1adbb42f0fd85ed3de8d44","abyssruins_kwe_0005":"bb1031b52f0fd85ed3de8d44","abyssruins_kwe_0006":"d5f24908960fd85ed3de8d44","abyssruins_kwe_0007":"bfbcf3fea10fd85ed3dbeede","abyssruins_kwe_0008":"37d4f200a20fd85ed3dbeede","abyssruins_kwe_0009":"3dd4f200a20fd85ed3dbeede","abyssruins_kwe_0010":"9a8a8101a20fd85ed3dbeede","abyssruins_kwe_0011":"ced4e501a20fd85ed3dbeede","abyssruins_kwe_0012":"99b30283d70fd85ed3de8d44","abyssruins_kwe_0013":"e2514886d70fd85ed3de8d44","abyssruins_kwe_0014":"c8351b88d70fd85ed3de8d44","abyssruins_kwe_0015":"85e8e188d70fd85ed3de8d44","abyssruins_kwe_0016":"4e2aa789d70fd85ed3de8d44","abyssruins_kwe_0017":"3785308ad70fd85ed3de8d44","abyssruins_kwe_0018":"3b5c328bd70fd85ed3de8d44","abyssruins_kwe_0019":"3122ef8b681110ffe0628079","abyssruins_kwe_0020":"025e8875741110ffe0628079","abyssruins_kwe_0021":"0f1a4466d611d85ed3dbeede","abyssruins_kwe_0022":"d2d3a992d61174563cc0fd43","abyssruins_kwe_0023":"3b938d8fd611d85ed3dbeede","abyssruins_kwe_0024":"2818e491d611d85ed3dbeede","abyssruins_kwe_0025":"298ed892d611d85ed3dbeede","abyssruins_kwe_0026":"dc43d712ed11d85ed3dbeede","abyssruins_kwe_0028":"28761a68d61174563cc0fd43","abyssruins_kwe_0029":"dfba0169d61174563cc0fd43","abyssruins_kwe_0030":"2140396fd61110ffe0843b48","abyssruins_kwe_0031":"fe086669d61110ffe0843b48","abyssruins_kwe_0032":"c9621380d61110ffe0843b48","abyssruins_kwe_0033":"4fef88c0d611d85ed3de8d44","abyssruins_kwe_0034":"d6943772d611d85ed3de8d44","abyssruins_kwe_0035":"5af25270d611d85ed3de8d44","abyssruins_kwe_0036":"5e7ad46ed611d85ed3de8d44","abyssruins_kwe_0037":"bbc6076ed611d85ed3de8d44","abyssruins_kwe_0038":"34cbfd6cd611d85ed3de8d44","abyssruins_kwe_0039":"5384b06bd611d85ed3de8d44","abyssruins_kwe_0040":"15a6f46ad611d85ed3de8d44","abyssruins_ocean_0001_dlc01":"ae7b010c7a1374563c6a6f71","abyssruins_ocean_0002_dlc01":"51d905037b1374563c6a6f71","abyssruins_ocean_0003_dlc01":"a773010e7b1374563c6a6f71","abyssruins_ocean_0004_dlc01":"db34a9137b1374563c6a6f71","abyssruins_ocean_0005_dlc01":"baa9eddc7b1374563c6a6f71","abyssruins_ocean_0006_dlc01":"22bcc2e37b1374563c6a6f71","abyssruins_ocean_0007_dlc01":"e2e83ceb7b1374563c6a6f71","abyssruins_ocean_0008_dlc01":"1df339aa771310ffe0628079","abyssruins_ocean_0009_dlc01":"75acd2d2771310ffe0628079","abyssruins_ocean_0010_dlc01":"cce9d5f77b1374563c6a6f71","abyssruins_ocean_0011_dlc01":"3c2fb1f17b1310ffe0628079","abyssruins_ocean_0012_dlc01":"4fbd54e87b1310ffe0628079","abyssruins_ocean_0013_dlc01":"e33a46e07b1310ffe0628079","abyssruins_ocean_0014_dlc01":"0a2a41de7b1310ffe0628079","abyssruins_ocean_0015_dlc01":"d685d4ef7b1310ffe0628079","abyssruins_ocean_0016_dlc01":"10b229b97b1310ffe0628079","abyssruins_ocean_0017_dlc01":"253582b67b1310ffe0628079","abyssruins_ocean_0018_dlc01":"778cafb27b1310ffe0628079","abyssruins_ocean_0019_dlc01":"be9273a87b1310ffe0628079","abyssruins_ocean_0020_dlc01":"af6c95a37b1310ffe0628079"};
const SaveFile = (() => {
  const DONE = 5;
  const err = (code, msg) => Object.assign(new Error(msg || code), { code });
  const hex = s => Uint8Array.from(s.match(/../g), x => parseInt(x, 16));
  const BASE = hex('C41B8E730DF259A637CC04E9B12F9668DA107A853E61F9224DB80AD75C13EF90').subarray(0, 31);
  const PREFIX = { 1: '^Qgbrm/.#@`zsr]\\@rvfal#"', 2: '^Pearl--#Abyss__@!!' };
  function keyOf(version) {
    const m = new TextEncoder().encode(PREFIX[version] + 'PRIVATE_HMAC_SECRET_CHECK'), k = new Uint8Array(32);
    for (let i = 0; i < 31; i++) k[i] = BASE[i] ^ m[i];
    return k;
  }
  /* counter (4 bytes) || nonce (12 bytes), as the save stores them */
  function chacha20(key, nonce16, data) {
    const kv = new DataView(key.buffer, key.byteOffset, 32), nv = new DataView(nonce16.buffer, nonce16.byteOffset, 16);
    const s = new Uint32Array(16), x = new Uint32Array(16), out = new Uint8Array(data.length);
    s.set([0x61707865, 0x3320646e, 0x79622d32, 0x6b206574]);
    for (let i = 0; i < 8; i++) s[4 + i] = kv.getUint32(i * 4, true);
    for (let i = 0; i < 4; i++) s[12 + i] = nv.getUint32(i * 4, true);
    const q = (a, b, c, d) => {
      x[a] += x[b]; let t = x[d] ^ x[a]; x[d] = t << 16 | t >>> 16;
      x[c] += x[d]; t = x[b] ^ x[c]; x[b] = t << 12 | t >>> 20;
      x[a] += x[b]; t = x[d] ^ x[a]; x[d] = t << 8 | t >>> 24;
      x[c] += x[d]; t = x[b] ^ x[c]; x[b] = t << 7 | t >>> 25;
    };
    for (let o = 0; o < data.length; o += 64) {
      x.set(s);
      for (let r = 0; r < 10; r++) {
        q(0, 4, 8, 12); q(1, 5, 9, 13); q(2, 6, 10, 14); q(3, 7, 11, 15);
        q(0, 5, 10, 15); q(1, 6, 11, 12); q(2, 7, 8, 13); q(3, 4, 9, 14);
      }
      for (let i = 0; i < 16; i++) x[i] += s[i];
      for (let i = 0, n = Math.min(64, data.length - o); i < n; i++) out[o + i] = data[o + i] ^ (x[i >> 2] >>> ((i & 3) * 8));
      if (++s[12] === 0) s[13]++;
    }
    return out;
  }
  function lz4(src, size) {
    const out = new Uint8Array(size); let i = 0, o = 0;
    /* no inner function here may change `i`: Chrome's Maglev compiler then got the first read of a page wrong */
    while (i < src.length) {
      const token = src[i++]; let lit = token >> 4, n = (token & 15) + 4, b = 255;
      if (lit === 15) while (b === 255) { if (i >= src.length) throw err('bad'); b = src[i++]; lit += b; }
      if (i + lit > src.length || o + lit > size) throw err('bad');
      out.set(src.subarray(i, i + lit), o); i += lit; o += lit;
      if (i >= src.length) break;
      const off = src[i] | src[i + 1] << 8; i += 2;
      if (n === 19) for (b = 255; b === 255;) { if (i >= src.length) throw err('bad'); b = src[i++]; n += b; }
      if (!off || off > o || o + n > size) throw err('bad');
      /* a copy may overlap itself: done in pieces that double */
      const from = o - off, end = o + n;
      while (o < end) { const c = Math.min(o - from, end - o); out.copyWithin(o, from, from + c); o += c; }
    }
    if (o !== size) throw err('bad');
    return out;
  }
  async function decrypt(raw) {
    if (raw.length < 0x90 || String.fromCharCode(...raw.subarray(0, 4)) !== 'SAVE') throw err('bad', 'not a Crimson Desert save');
    const v = new DataView(raw.buffer, raw.byteOffset, raw.byteLength), version = v.getUint16(4, true);
    if (!PREFIX[version]) throw err('bad', 'unsupported save version ' + version);
    const usize = v.getUint32(0x12, true), psize = v.getUint32(0x16, true);
    if (0x80 + psize > raw.length || usize > 2 ** 28) throw err('bad', 'truncated save');
    const key = keyOf(version), comp = chacha20(key, raw.slice(0x1A, 0x2A), raw.subarray(0x80, 0x80 + psize));
    if (globalThis.crypto?.subtle) {  // only there on https and localhost; the format checks itself anyway
      const k = await crypto.subtle.importKey('raw', key, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
      const mac = new Uint8Array(await crypto.subtle.sign('HMAC', k, comp));
      if (mac.some((b, i) => b !== raw[0x2A + i])) throw err('bad', 'incomplete or modified save');
    }
    /* the save has no checksum of the unpacked data: unpack until two results in a row agree */
    let a = lz4(comp, usize);
    for (let i = 0; i < 4; i++) { const b = lz4(comp, usize); if (same(a, b)) return b; a = b; }
    throw err('bad');
  }
  function same(a, b) {
    const n = a.length >> 2, x = new Uint32Array(a.buffer, 0, n), y = new Uint32Array(b.buffer, 0, n);
    for (let i = 0; i < n; i++) if (x[i] !== y[i]) return false;
    for (let i = n * 4; i < a.length; i++) if (a[i] !== b[i]) return false;
    return true;
  }

  /* ---- the body: types, table of contents, objects ---- */
  /* something this reader does not know; `out`: what was read up to there (save/reader.py) */
  class Fail extends Error {}
  const soft = e => e instanceof Fail || e instanceof RangeError;
  class Body {
    constructor(b) {
      if (b[0] !== 0xff || b[1] !== 0xff || b[2] !== 4 || b[3] !== 0) throw err('bad', 'unexpected body');
      this.b = b; this.v = new DataView(b.buffer, b.byteOffset, b.byteLength); this.types = []; this.toc = [];
      this.partial = new Set(); this.schema(); this.cache = {};
    }
    schema() {
      const v = this.v, at = { p: 0x0E };
      const u16 = () => { const p = at.p; at.p = p + 2; return v.getUint16(p, true); }, u32 = () => { const p = at.p; at.p = p + 4; return v.getUint32(p, true); };
      const str = () => { const n = u32(), p = at.p; let s = ''; for (let i = 0; i < n; i++) s += String.fromCharCode(this.b[p + i]); at.p = p + n; return s; };
      u16(); u16();
      const count = u16(); let name = str();
      for (let t = 0; t < count; t++) {
        const fc = u16(), fields = [];
        for (let i = 0; i < fc; i++) { const f = { name: str(), type: str().toLowerCase(), kind: u16(), size: u16() }; u32(); fields.push(f); }
        this.types.push({ name, fields });
        if (t < count - 1) name = str();
      }
      u32(); const n = u32(); u32(); let p = at.p;
      for (let i = 0; i < n; i++) { this.toc.push([v.getUint32(p, true), v.getUint32(p + 12, true), v.getUint32(p + 16, true)]); p += 20; }
    }
    scalar(o, f) {
      const n = f.size, t = f.type, v = this.v;
      if (t === 'bool' && n === 1) return this.b[o] !== 0;
      if ((t.includes('float') || t === 'quaternion' || t === 'transform') && n % 4 === 0) {
        if (n === 4) return v.getFloat32(o, true);
        if (n === 8 && t.includes('float')) return v.getFloat64(o, true);
        return Array.from({ length: n / 4 }, (_, i) => v.getFloat32(o + i * 4, true));
      }
      const s = t.startsWith('int');
      if (n === 1) return s ? v.getInt8(o) : v.getUint8(o);
      if (n === 2) return s ? v.getInt16(o, true) : v.getUint16(o, true);
      if (n === 4) return s ? v.getInt32(o, true) : v.getUint32(o, true);
      if (n === 8) return v.getUint32(o, true) + (s ? v.getInt32(o + 4, true) : v.getUint32(o + 4, true)) * 2 ** 32;
      if (f.name === '_sceneObjectUuid') return Array.from(this.b.subarray(o, o + 12), x => x.toString(16).padStart(2, '0')).join('');
      return null;  // ids no page needs
    }
    /* every block of this name; one that can't be read is left out, without calling the save incomplete */
    every(name) {
      const out = [];
      for (const [cls, off, size] of this.toc) {
        const td = this.types[cls]; if (!td || td.name !== name) continue;
        try { let n = this.v.getUint16(off, true); if (n < 1 || n > 16) n = Math.max(1, Math.ceil(td.fields.length / 8)); out.push(this.walk(td, off + 2, n, off + 2 + n + 4, off + size)[0]); } catch (e) { if (!soft(e)) throw e; if (e.out) out.push(e.out); }
        this.skipped = false;
      }
      return out;
    }
    first(name) {
      if (name in this.cache) return this.cache[name];
      let out = null;
      for (const [cls, off, size] of this.toc) {
        const td = this.types[cls];
        if (!td || td.name !== name) continue;
        try {
          let n = this.v.getUint16(off, true); if (n < 1 || n > 16) n = Math.max(1, Math.ceil(td.fields.length / 8));
          out = this.walk(td, off + 2, n, off + 2 + n + 4, off + size)[0];
        } catch (e) { if (!soft(e)) throw e; out = e.out || null; this.skipped = true; }
        if (this.skipped) this.partial.add(name);
        this.skipped = false;
        break;
      }
      return this.cache[name] = out;
    }
    walk(td, mask, mlen, cur, limit) {
      const out = {};
      try { return [out, this.fields(out, td, mask, mlen, cur, limit)]; }
      catch (e) { if (!soft(e)) throw e; const f = new Fail(); f.out = out; throw f; }  // what came before is good
    }
    /* every element closes with its own length: its end is found without understanding it */
    resync(payload, limit, same) {
      const v = this.v, end = Math.min(limit - 3, payload + (1 << 20));
      for (let c = payload + 4; c < end; c++) if (v.getUint32(c, true) === c - payload && (same == null || this.classAt(c + 4, limit) === same)) return c + 4;
      return null;
    }
    /* the next whole element of a list after a broken one: same class, and its length adds up */
    next(cur, limit, same) {
      if (same == null) return null;
      this.strict = true;
      try {
        for (let p = cur + 1, end = Math.min(limit - 18, cur + (1 << 20)); p < end; p++) {
          if (this.b[p + 1] || this.classAt(p, limit) !== same) continue;
          try { this.locator(p, limit, 4); return p; } catch (e) { if (!soft(e)) throw e; }
        }
      } finally { this.strict = false; }
      return null;
    }
    classAt(p, limit) {
      if (p + 18 > limit) return null;
      const n = this.v.getUint16(p, true); return n >= 1 && n <= 16 ? this.v.getUint16(p + 2 + n, true) : null;
    }
    fields(out, td, mask, mlen, cur, limit) {
      const b = this.b, v = this.v;
      for (let i = 0; i < td.fields.length; i++) {
        const f = td.fields[i], k = f.kind, on = (i >> 3) < mlen && b[mask + (i >> 3)] >> (i & 7) & 1;
        if (!on) { if (k === 3 || k === 6 || k === 7) { if (cur >= limit || b[cur] !== 1) throw new Fail(); cur++; } continue; }
        if (k === 0 || k === 2) { if (!f.size || cur + f.size > limit) throw new Fail(); out[f.name] = this.scalar(cur, f); cur += f.size; }
        else if (k === 1) { const e = cur + 4 + v.getUint32(cur, true) * f.size; if (e > limit) throw new Fail(); cur = e; }  // texts
        else if (k === 3) {
          if (cur + 5 > limit || b[cur] !== 0) throw new Fail();
          const n = v.getUint32(cur + 1, true), ds = cur + 5, de = ds + n * f.size; if (n >= 0x10000 || de > limit) throw new Fail();
          const a = out[f.name] = []; for (let j = ds; j < de; j += f.size) a.push(this.scalar(j, f));
          cur = de;
        } else if (k === 4 || k === 5) { try { [out[f.name], cur] = this.locator(cur, limit, k); } catch (e) { if (e.out) out[f.name] = e.out; throw e; } }
        else if (k === 6 || k === 7) {
          if (cur + 18 > limit || b[cur] !== 0) throw new Fail();
          const n = b[cur + 1] | b[cur + 2] << 8 | b[cur + 3] << 16 || v.getUint32(cur + 4, true); cur += 18;
          const a = out[f.name] = []; let same = this.classAt(cur, limit), lost = false;
          for (let j = 0; j < n; j++) {
            const at = this.classAt(cur, limit); let r;
            if (lost && at !== same) break;  // more than one was skipped: this is what follows the list
            try { r = this.locator(cur, limit, 4, j < n - 1); same = at; } catch (e) {
              if (!soft(e)) throw e;
              if (e.out) a.push(e.out);
              const after = this.strict ? null : this.next(cur, limit, same);
              if (after == null) throw e;
              cur = after; lost = this.skipped = true; continue;
            }
            a.push(r[0]); cur = r[1];
          }
        } else throw new Fail();
      }
      return cur;
    }
    locator(cur, limit, kind, more) {
      const v = this.v; let p = cur;
      if (kind === 5) { let d = 0; for (; d < 9; d++) { const n = cur + d + 2 <= limit ? v.getUint16(cur + d, true) : 0; if (n >= 1 && n <= 16) break; } if (d === 9) throw new Fail(); p = cur + d; }
      if (p + 18 > limit) throw new Fail();
      const n = v.getUint16(p, true); if (n < 1 || n > 16) throw new Fail();
      const cls = v.getUint16(p + 2 + n, true), td = this.types[cls], payload = p + 2 + n + 2 + 1 + 12;
      if (!td || payload + 8 > limit) throw new Fail();
      let obj, c, fail = null;
      try { [obj, c] = this.walk(td, p + 2, n, payload + 4, limit); } catch (e) { if (!soft(e)) throw e; fail = e; obj = e.out; }
      if (!fail && c + 4 <= limit && v.getUint32(c, true) === c - payload) return [obj, c + 4];
      const end = this.strict ? null : this.resync(payload, limit, more ? cls : null);
      if (end == null) { fail = fail || new Fail(); fail.out = obj; throw fail; }
      this.skipped = true;
      return [obj, end];
    }
  }

  /* the map fog, at 20 world units a cell: lengths of the runs not walked / walked, as text small enough to keep */
  const FOG_N = 1744;
  function fogOf(f) {
    const c = f?._codeList, l = f?._lengthList; if (!c?.length || c.length !== l?.length) return null;
    const row = FOG_N / 4, by = new Uint8Array(row * FOG_N * 2); let o = 0;
    for (let i = 0; i < c.length && o < by.length; i++) { by.fill(c[i], o, o + l[i]); o += l[i]; }
    if (o < by.length) return null;
    const out = []; let on = 0, n = 0;
    const put = v => { while (v > 127) { out.push(v & 127 | 128); v >>>= 7; } out.push(v); };
    for (let y = 0; y < FOG_N; y++) for (let x = 0; x < FOG_N; x++) {
      const at = 2 * y * row + (x >> 2), w = (by[at] | by[at + row]) >> 2 * (x & 3) & 3 ? 1 : 0;
      if (w !== on) { put(n); n = 0; on = w; } n++;
    }
    put(n);
    let s = ''; for (const b of out) s += String.fromCharCode(b);
    return btoa(s);
  }
  function fogCells(text) {
    const b = Uint8Array.from(atob(text), x => x.charCodeAt(0)), cells = new Uint8Array(FOG_N * FOG_N); let o = 0, on = 0;
    for (let i = 0; i < b.length;) { let v = 0, k = 0, x; do { x = b[i++]; v |= (x & 127) << k; k += 7; } while (x & 128); if (on) cells.fill(1, o, o + v); o += v; on ^= 1; }
    return cells;
  }
  function heroesOf(body, clan) {
    const tr = body.first('TransformSaveData'), fs = tr?._fieldSaveDataList || [], cur = fs.find(f => f?._fieldInfoKey === tr._lastfieldInfoKey) || fs[0], out = [];
    if (cur?._position) {
      const [x, y, z] = cur._position, r = cur._rotation, yaw = r?.length === 4 ? Math.atan2(2 * (r[3] * r[1] + r[0] * r[2]), 1 - 2 * (r[1] * r[1] + r[2] * r[2])) * 180 / Math.PI : 0;
      out.push({ x, y, z, yaw, id: 'kliff' });
    }
    for (const m of clan?._mercenaryDataList || []) {
      const id = { 4: 'damian', 6: 'oongka' }[m?._characterKey], p = m?._spawnPosition;
      if (id && p?.length === 3 && p.some(Boolean)) out.push({ x: p[0], y: p[1], z: p[2], yaw: (m._spawnYaw || 0) * 180 / Math.PI, id });
    }
    return out;
  }

  /* ---- what the pages use: save/progress.py extract() ---- */
  function extract(body) {
    const q = body.first('QuestSaveData'), list = (o, k) => (o && o[k]) || [];
    if (!q) throw err(body.types.some(t => t.name === 'LobbySaveData') && !body.first('QuestSaveData') && body.first('LobbySaveData') ? 'lobby' : 'bad');
    const quests = {}, missions = {}, items = new Set(), held = new Set();
    for (const x of list(q, '_questStateList')) if ('_questKey' in x) quests[x._questKey] = x._state || 0;
    for (const x of list(q, '_missionStateList')) if ('_key' in x) missions[x._key] = x._state || 0;
    if (!Object.keys(quests).length && !Object.keys(missions).length) throw err('bad', 'no quests were found in it');  // never a silent 0%
    const inv = body.first('InventorySaveData'), eq = body.first('EquipmentSaveData'), merc = body.first('MercenaryClanSaveData');
    for (const bag of list(inv, '_inventorylist')) for (const it of list(bag, '_itemList')) if (it?._itemKey) items.add(it._itemKey);
    for (const e of list(eq, '_list')) if (e?._item?._itemKey) items.add(e._item._itemKey);
    const walk = o => {
      if (Array.isArray(o)) { for (const x of o) if (x && typeof x === 'object') walk(x); return; }
      if (o._itemKey && ('_itemNo' in o || '_currentEndurance' in o)) held.add(o._itemKey);
      for (const k in o) if (o[k] && typeof o[k] === 'object') walk(o[k]);
    };
    for (const o of [inv, eq, merc]) if (o) walk(o);
    const objs = body.every('FieldSaveData').flatMap(o => list(o, '_fieldGimmickSaveDataList')).filter(x => x?._originSpawnTransform?.length === 10);
    const where = (what, state) => objs.filter(x => x._gimmickInfoKey === what && x._initStateNameHash === state).map(x => [x._originSpawnTransform[7], x._originSpawnTransform[9]]);
    const res = {
      quests, missions, know: list(body.first('KnowledgeSaveData'), '_list').filter(x => '_key' in x).map(x => x._key),
      discovered: list(body.first('DiscoveredLevelGimmickSceneObjectSaveData'), '_discoveredLevelGimmickSceneObjectSaveDataList')
        .map(x => ({ type: x._levelGimmickSceneObjectInfoKey, pos: x._fogPivotPosition, done: !!x._isCompleted, id: x._sceneObjectUuid })),
      lit: where(1003226, 353047760), taken: where(1004255, 2255254665),  // Abyss nexuses in their lit state, sealed artifacts taken
      opened: objs.filter(x => LIDS.has(x._gimmickInfoKey) && x._initStateNameHash === 2255254665).map(x => x._originSpawnTransform.slice(7)),
      bars: objs.filter(x => BARS.has(x._gimmickInfoKey) && x._initStateNameHash === 2255254665).map(x => x._originSpawnTransform.slice(7)),  // gold and silver taken
      items, held: new Set([...held, ...items]), mercs: new Set(list(merc, '_mercenaryDataList').map(m => m?._characterKey)),
    };
    res.fog = fogOf(body.first('FogSaveData')?._fogRLESaveData); res.heroes = heroesOf(body, merc);
    res.partial = [...body.partial];
    return res;
  }

  /* ---- compute.py: normalize, points_done, owned; then the shape of progressOut() ---- */
  function normalize(p, cat) {
    const endless = m => cat.missions[m]?.endless;
    for (const q of Object.values(cat.quests)) {
      if (p.quests[q.key] === DONE || !q.missions.some(endless)) continue;
      const need = q.missions.filter(m => !endless(m) && cat.missions[m].title && !cat.missions[m].name.endsWith('_Start'));
      if (need.every(m => p.missions[m] === DONE)) p.quests[q.key] = DONE;
    }
    // a lit nexus counts, also when the save has no entry for its part of the challenge (#25); compute.py lit_nexuses()
    const seen = new Set(p.discovered.map(d => d.id));
    p.nexusFound = [];
    for (const pt of cat.points?.abyss_ruins || []) {
      if (!pt.mission || p.missions[pt.mission] === DONE) continue;
      const found = seen.has(NEXUS_ID[pt.src]);
      if (p.lit.some(([x, z]) => Math.abs(x - pt.pos[0]) < 25 && Math.abs(z - pt.pos[2]) < 25) || (found && !(pt.mission in p.missions))) p.missions[pt.mission] = DONE;
      else if (found) p.nexusFound.push(pt.mission);
    }
    const know = new Set(p.know);
    for (const i of cat.items || []) if (i.know && i.cat !== 'home' && i.cat !== 'steed' && p.items.has(i.key)) know.add(i.know);
    p.know = [...know];
    return p;
  }
  function pointsDone(p, cat) {
    const out = {}, types = cat.pointTypes || {}, info = Object.entries(cat.gimmickTypes || {});
    for (const [cid, pts] of Object.entries(cat.points || {})) {
      if (cid === 'sealed_artifact') {  // the object left in the world, or a finished step at that very spot
        const spots = p.taken.concat(Object.values(cat.missions).filter(m => m.pos && p.missions[m.key] === DONE && m.name.startsWith('Challenge_SealedArtifact_')).map(m => [m.pos[0], m.pos[2]]));
        const got = pts.flatMap((pt, i) => spots.some(([x, z]) => Math.abs(x - pt.pos[0]) < 3 && Math.abs(z - pt.pos[2]) < 3) ? [i] : []);
        if (got.length) out[cid] = got;
        continue;
      }
      if (cid === 'vein') {  // each vein found is listed by its own type, the name of its level file
        const found = new Set(p.discovered.map(d => (cat.gimmickTypes?.[d.type] || '').toLowerCase()));
        const got = pts.flatMap((pt, i) => found.has(pt.src) ? [i] : []);
        if (got.length) out[cid] = got;
        continue;
      }
      if (cid === 'cave' || ['treasure', 'abyss_treasure', 'camp_treasure'].includes(cid)) {  // compute.py chest_open(), cave_done()
        const open = c => p.opened.some(([x, y, z]) => Math.abs(x - c.pos[0]) < 2 && Math.abs(z - c.pos[2]) < 2 && Math.abs(y - c.pos[1]) < 4);
        const near = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]), type = d => cat.gimmickTypes?.[d.type] || '';
        const been = pt => pt.src in VEINS || pt.src in MINES ? p.discovered.some(d => type(d) === VEINS[pt.src] || (type(d).startsWith('Mine') && d.id && (MINES[pt.src] || '').includes(String(d.id).slice(0, 24))))
          : LOOT.includes(pt.src) ? p.bars.concat(p.opened).some(x => near(x, pt.pos) < 40) : null;  // null: not one of them
        const got = pts.flatMap((pt, i) => { const b = cid === 'cave' ? been(pt) : null; if (b !== null) return b ? [i] : []; const T = cat.points.treasure || [], own = T.filter(c => c.src === pt.src), l = cid !== 'cave' ? [pt] : own.length ? own : T.filter(c => near(c.pos, pt.pos) < 50); return l.length && l.every(open) ? [i] : []; });
        if (got.length) out[cid] = got;
        continue;
      }
      const want = new Set(types[cid] || []), keys = new Set(info.filter(([, v]) => want.has(v)).map(([k]) => +k));
      const cand = p.discovered.filter(d => d.pos && (!keys.size || keys.has(d.type))), done = [];
      pts.forEach((pt, i) => {
        if (pt.mission) { if (p.missions[pt.mission] === DONE || p.quests[pt.quest] === DONE) done.push(i); return; }
        const d = cand.find(c => Math.abs(c.pos[0] - pt.pos[0]) < 40 && Math.abs(c.pos[2] - pt.pos[2]) < 40);
        if (d && (d.done || !want.size)) done.push(i);
      });
      if (done.length) out[cid] = done;
    }
    return out;
  }
  function owned(p, cat) {
    const out = (cat.items || []).filter(i => i.chars?.length ? i.chars.some(c => p.mercs.has(c)) : p.held.has(i.key)).map(i => i.key);
    return out.concat((cat.honorary?.people || []).filter(x => p.mercs.has(x.char)).map(x => x.key));
  }
  function marks(p, cat, model) {
    normalize(p, cat);
    const ones = a => Object.fromEntries(a.map(k => [k, 1])), nums = o => Object.keys(o).map(Number);
    const quests = nums(p.quests).filter(k => p.quests[k] === DONE && cat.quests[k]), all = new Set(quests);
    const missions = nums(p.missions).filter(k => { const m = p.missions[k] === DONE && cat.missions[k]; return m && !all.has(m.quest) && !(m.parent && p.missions[m.parent] === DONE); });
    const [d, tt] = model ? model.chapters(p).reduce((s, c) => [s[0] + c.done, s[1] + c.total], [0, 0]) : [0, 0];
    return { chapter: tt && d >= tt ? 'done' : null, quests: ones(quests), missions: ones(missions), points: pointsDone(p, cat),
      know: p.know.filter(k => cat.knowledge[k]?.title), own: ones(owned(p, cat)), fog: p.fog, heroes: p.heroes, nexusFound: p.nexusFound };
  }
  return { decrypt, read: async bytes => extract(new Body(await decrypt(bytes))), marks, fogCells, FOG_N };
})();
if (typeof module !== 'undefined') module.exports = SaveFile;
