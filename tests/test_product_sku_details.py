"""Offline page fragments matching the observed offer structure, with synthetic IDs."""
import json

import pytest

from test_product_sku import PID, URL, page, trade_page
from api.sku_service import restore_result
from api.sku_v2_converter import convert_result
from product_sku.parser import parse_detail


def test_verified_offer_round_trip():
    root, model = trade_page()
    root['result']['data'] = {'Root': {'fields': {'dataJson': {
        'offerBaseInfo': {'offerId': PID, 'sellerUserId': 123, 'sellerMemberId': 'demo'},
        'sellerSign': {'isTp': False, 'isSlsj': True, 'signs': {'isFactoryDealer': True}},
        'sevenDaysRefund': False, 'easeBuyDealer': {'showText': ['延期必赔', None]},
        'orderParamModel': {'orderParam': {'saledCount': 0}}, 'tempModel': {'saledCount': 999},
    }}}}
    model['sellerModel'] = {
        'companyName': '示例工厂', 'loginId': '示例', 'winportUrl': 'https://shop.1688.com',
        'sellerSign': {'signs': {'isIndustrySeller': False, 'isEaseBuyDealer': True}},
    }
    model['detailBusiness'] = {
        'shopBaseInfo': {'cardType': 'factory', 'sellerSlrServiceScore': '5.0分', 'byrRepeatRate3m': '68.33%'},
        'offerCrossBorderModel': {'riskPassed': True}, 'offerSupply': 'xh',
        'deliveryLimitTimeModel': {'limitTimeDay': 2, 'limitTimeDesc': '承诺48小时发货',
                                   'expectSendHour': 25, 'expectTimeDesc': '预计', 'orderCntLevelText': '高'},
        'buyerProtectionAttrs': {'delivery_service_name': '48小时发货'},
        'buyerProtectionModel': [{'serviceName': '晚发必赔', 'agreeDeliveryHours': 48}],
        'favorCount': 27, 'rateInfo': {'goodRates': 0.98, 'goodsGrade': 4.9},
    }
    model['offerDetail'].update(
        status='PUBLISHED', offerType='fashion', leafCategoryId=1048256, leafCategoryName='套装',
        topCategoryId=1, secondCategoryId='2', offerSystemAttributes={'createDate': 1742016350000},
        wirelessVideo={'coverUrl': 'https://img.alicdn.com/cover.jpg',
                       'videoUrls': {'ios': 'javascript:void(0)', 'android': 'https://video.taobao.com/a.mp4'}},
        offerSign={'preSaleOffer': False, 'preSell': True, 'onlyNPorcessingOffer': False,
                   'offerModelSign': {'isSupplyStockOffer': True, 'fx48hPickupAssr': False}},
        featureAttributes=[{'fid': 401, 'name': '风格', 'value': '优雅', 'values': ['优雅', None]}],
    )
    model['detailDescription'].update(
        deliveryLimit=3, protectionInfoList=[{'serviceName': '晚发必赔'}, {'serviceName': '退货'}],
        dataDesc={'payOrder30DayStr': '100+'}, offerUVOf7Day=37,
        freightInfo={'unitWeight': 0.45, 'location': '广东省佛山市', 'totalCost': 8.0,
                     'freeEndAmount': -1, 'freeDeliverFee': False, 'deliveryFee': 'TEMPLATED'},
        pieceWeightScale={'pieceWeightScaleInfo': [
            {'skuId': 901, 'weight': 450, 'length': 38, 'height': 1, 'width': 32, 'volume': 1216},
            {'weight': 460},
        ]},
    )
    model['tradeModel'].update(
        beginAmount=2, canBookedAmount=9977, unit='件', minPrice='36.00', maxPrice='40.00',
        offerPriceModel={'currentPrices': [{'beginAmount': 2, 'price': '36.00'}]},
        mixModel={'mixAmount': 10, 'mixNumber': 1, 'mixOneForSale': True, 'supportMix': True},
    )
    model['tradeModel']['skuMap'][0].update(saleCount=0, canBookCount=9977)
    model['consignModel'] = {'consignOffer': True, 'hasConsignPrice': False,
                             'consignSign': {'supportDistribution': True}}
    result = parse_detail(page(root), URL)
    assert result.ok
    restored = restore_result(json.loads(json.dumps(result.to_dict())))
    assert restored == result
    data = convert_result(restored).data
    assert data.product.status == 'PUBLISHED' and data.product.leaf_category_id == '1048256'
    assert data.product.create_date == 1742016350000 and data.product.cross_border_risk_passed
    assert data.product.video_url == 'https://video.taobao.com/a.mp4'
    assert data.seller.user_id == '123' and data.seller.member_id == 'demo'
    assert data.seller.company_name == '示例工厂' and data.seller.service_score == '5.0分'
    assert data.seller.repeat_rate_3m == '68.33%' and data.seller.is_tp is False
    assert data.seller.is_factory_dealer and data.seller.is_ease_buy_dealer
    assert data.fulfillment.limit_time_day == 2 and data.fulfillment.expect_send_hour == 25
    assert data.fulfillment.agree_delivery_hours == 48 and data.fulfillment.seven_days_refund is False
    assert data.fulfillment.pre_sale_offer is False and data.fulfillment.is_supply_stock_offer
    assert data.fulfillment.service_names == ['晚发必赔', '退货']
    assert data.fulfillment.ease_buy_texts == ['延期必赔']
    assert data.logistics.free_end_amount == -1 and data.logistics.total_cost == 8
    assert data.packaging.unit_weight == 0.45 and data.packaging.pieces[0].weight == 450
    assert data.packaging.pieces[0].sku_id == '901' and data.packaging.pieces[1].sku_id is None
    assert data.attributes[0].fid == '401' and data.attributes[0].values == ['优雅']
    assert data.trade.current_prices[0].price == '36.00' and data.trade.mix_amount == 10
    assert data.trade.support_distribution and data.trade.has_consign_price is False
    assert data.metrics.sale_count == 0 and data.metrics.pay_order_30d == '100+'
    assert data.metrics.uv_7d == 37 and data.metrics.goods_grade == 4.9
    assert data.skus[0].sale_count == 0 and data.skus[0].stock == 9977


def test_old_persisted_payload_has_optional_defaults():
    old = {'product_id': PID, 'canonical_url': URL, 'status': 'partial_success', 'reason': 'sku_data_found',
           'skus': [{'sku_id': '901', 'specifications': [], 'stock': 0}], 'sku_count': 1}
    data = convert_result(restore_result(old)).data
    assert data.product.status is None and data.seller.company_name is None
    assert data.skus[0].sale_count is None and data.skus[0].stock == 0
    assert data.attributes == [] and data.fulfillment is data.logistics is data.packaging is None
    assert data.metrics is data.trade is None


@pytest.mark.parametrize('raw, expected', [('42', 42), (False, None), (-1, None), (2.5, None)])
def test_sale_count_and_fallbacks(raw, expected):
    root, model = trade_page()
    model['tradeModel']['skuMap'][0]['saleCount'] = raw
    model['detailDescription']['deliveryLimit'] = 2
    root['result']['data'] = {'Root': {'fields': {'dataJson': {'tempModel': {'saledCount': 31}}}}}
    data = convert_result(parse_detail(page(root), URL)).data
    assert data.skus[0].sale_count == expected and data.metrics.sale_count == 31
    assert data.fulfillment.limit_time_day == 2 and data.fulfillment.service_names == []
    assert data.attributes == [] and data.logistics is None


def test_conflicting_counts_and_foreign_fields_are_not_used():
    root, model = trade_page()
    model['tradeModel']['skuMap'][0].update(saleCount=4, canBookCount=2)
    root['result']['data'] = {'Root': {'fields': {'dataJson': {
        'offerBaseInfo': {'offerId': '999'}, 'sevenDaysRefund': True,
    }}}}
    other, other_model = trade_page()
    other_model['tradeModel']['skuMap'][0].update(saleCount=6, canBookCount=2)
    foreign, foreign_model = trade_page()
    foreign_model['offerDetail'].update(offerId='999', status='FOREIGN')
    data = convert_result(parse_detail(page(root) + page(other) + page(foreign), URL)).data
    assert data.skus[0].sale_count is None and data.skus[0].stock == 2
    assert data.product.status is None and data.fulfillment.seven_days_refund is None
