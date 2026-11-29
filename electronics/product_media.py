"""Model-specific manufacturer photos used for local catalogue previews."""

PRODUCT_MEDIA = {
    'Laptop': ('ideapad-slim-3-14irh10', 'https://psref.lenovo.com/Product/IdeaPad/IdeaPad_Slim_3_14IRH10', 'https://psref.lenovo.com/syspool/Sys/Image/IdeaPad/IdeaPad_Slim_3_14IRH10/IdeaPad_Slim_3_14IRH10_CT1_01.png'),
    'laptop-thinkbook-14-g7-iml': ('thinkbook-14-g7-iml', 'https://psref.lenovo.com/Product/ThinkBook/ThinkBook_14_G7_IML', 'https://psref.lenovo.com/syspool/Sys/Image/ThinkBook/ThinkBook_14_G7_IML/ThinkBook_14_G7_IML_CT1_01.png'),
    'laptop-thinkpad-e14-gen6-intel': ('thinkpad-e14-gen6-intel', 'https://psref.lenovo.com/Product/ThinkPad/ThinkPad_E14_Gen_6_Intel', 'https://psref.lenovo.com/syspool/Sys/Image/ThinkPad/ThinkPad_E14_Gen_6_Intel/ThinkPad_E14_Gen_6_Intel_CT1_01.png'),
    'Monitor': ('lenovo-l24i-40', 'https://psref.lenovo.com/Product/Lenovo_Monitors/Lenovo_L24i_40', 'https://psref.lenovo.com/syspool/Sys/Image/Lenovo_Monitors/Lenovo_L24i_40/Lenovo_L24i_40_CT1_01.png'),
    'monitor-l27i-40': ('lenovo-l27i-40', 'https://psref.lenovo.com/Product/Lenovo_Monitors/Lenovo_L27i_40', 'https://psref.lenovo.com/syspool/Sys/Image/Lenovo_Monitors/Lenovo_L27i_40/Lenovo_L27i_40_CT1_01.png'),
    'monitor-thinkvision-e24-30': ('thinkvision-e24-30', 'https://psref.lenovo.com/Product/ThinkVision/ThinkVision_E24_30', 'https://psref.lenovo.com/syspool/Sys/Image/ThinkVision/ThinkVision_E24_30/ThinkVision_E24_30_CT1_01.png'),
    'Printer': ('epson-l1250', 'https://www.epson.co.id/sthft-ecotank', 'https://mediaserver.goepson.com/ImConvServlet/imconv/f4dd4bd77165bb372e01117975a9f4521c898d51/original'),
    'printer-ecotank-l3250': ('epson-l3250', 'https://www.epson.co.id/sthft-ecotank', 'https://mediaserver.goepson.com/ImConvServlet/imconv/5e7cb2968644fa160c7bd285aaf40e8a9656bbe9/original'),
    'printer-ecotank-l4260': ('epson-l4260', 'https://www.epson.co.id/sthft-ecotank', 'https://mediaserver.goepson.com/ImConvServlet/imconv/a74c461f676e65d8133eabf00449521c5869eb43/original'),
}


def photo(sku):
    item = PRODUCT_MEDIA.get(sku)
    return dict(image='/assets/products/'+item[0]+'.webp',image_source=item[1]) if item else {}
